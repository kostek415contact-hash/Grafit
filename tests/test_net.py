import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest

from grafit.extensions import plugins, web
from grafit.llm import remote, server as srv
from grafit.workspace.project import ToolError
from .test_agent import app, env, ask, wait  # noqa: F401


class Site(BaseHTTPRequestHandler):
    log = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/away":
            self.send_response(302); self.send_header("Location", "http://example.invalid/x"); self.end_headers(); return
        if self.path == "/bin":
            self.send_response(200); self.send_header("Content-Type", "application/zip"); self.end_headers(); return
        body = b"<html><script>evil()</script><nav>menu</nav><h1>Tytul</h1><p>Tresc  strony</p></html>"
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Site.log.append((self.path, dict(self.headers), body))
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        ev = {"choices": [{"delta": {"content": "z sieci"}, "finish_reason": "stop"}]}
        self.wfile.write(("data: %s\n\ndata: [DONE]\n\n" % json.dumps(ev)).encode())


@pytest.fixture
def site():
    Site.log = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d" % httpd.server_address[1]
    httpd.shutdown()


def test_private_addresses_and_odd_urls_refused(site):
    for url in (site + "/", "http://localhost/", "http://192.168.1.1/", "http://10.0.0.5/", "http://169.254.169.254/",
                "http://[::1]/", "file:///etc/passwd", "http://user:pw@example.com/", "ftp://x/y"):
        with pytest.raises(ToolError):
            web.run("web_fetch", {"url": url})
    with pytest.raises(ToolError):
        web.target("web_search", {"query": "a\nsecret=1"}, "")
    with pytest.raises(ToolError):
        web.target("web_search", {"query": "x" * 301}, "")


def test_fetch_text_redirect_and_type(site):
    text, status = web.run("web_fetch", {"url": site + "/"}, allow_private=True)
    assert "Tytul\nTresc strony" in text and "evil" not in text and "menu" not in text and "UNTRUSTED" in text
    with pytest.raises(ToolError, match="redirects"):
        web.run("web_fetch", {"url": site + "/away"}, allow_private=True)
    with pytest.raises(ToolError, match="Not a text"):
        web.run("web_fetch", {"url": site + "/bin"}, allow_private=True)


def test_search_parsing_and_domains(monkeypatch):
    page = ('<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fdocs.python.org%2F3%2F&rut=1">Docs <b>Py</b></a>'
            '<a class="result__snippet">Opis wyniku</a>')
    monkeypatch.setattr(web, "get", lambda url, private=False, hops=4: ("text/html", page))
    text, status = web.run("web_search", {"query": "python"})
    assert "Docs Py\nhttps://docs.python.org/3/\nOpis wyniku" in text and status == "1 wyników"
    assert web.host_allowed("docs.python.org", ["python.org"]) and not web.host_allowed("evilpython.org", ["python.org"])


def fetch(url):
    return {"tool_calls": [{"name": "web_fetch", "arguments": {"url": url}}]}


def fake_run(name, args, search_url="", allow_private=False):
    return "PAGE " + args.get("url", args.get("query", "")), "1k znaków"


def test_web_needs_permission_but_auto_edits_stay_auto(env, monkeypatch):
    win, proj, H = env
    monkeypatch.setattr(web, "run", fake_run)
    win.cfg.data["web"] = {"mode": "ask", "allowed": [], "searx": ""}
    win.ui.mode_box.setCurrentIndex(1)
    edit = {"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}}
    H.script = [fetch("https://docs.python.org/3/"), {"tool_calls": [edit]}, {"text": ["ok"]}]
    ask(win, "sprawdź dokumentację")
    assert wait(lambda: not win.ui.ask.isHidden() and win.outside.web_call is not None)
    assert "docs.python.org" in win.ui.ask.label.text() and win.outside.web_worker is None and win.switches.busy
    win.ui.ask.buttons[1].click()                                   # always for this domain
    assert wait(lambda: not win.switches.busy), "the internet is asked about; file changes in auto mode are not"
    assert win.agent.awaiting is None and "Run" in (proj.root / "Assets/Scripts/Player.cs").read_text()
    assert "docs.python.org" in win.cfg.data["web"]["allowed"] and win.switches.web_tainted
    assert "PAGE https://docs.python.org/3/" in [m for m in win.chats.session.messages if m["role"] == "tool"][0]["content"]


def test_web_refused_off_and_stop(env, monkeypatch):
    win, proj, H = env
    monkeypatch.setattr(web, "run", fake_run)
    H.script = [fetch("https://a.com/"), {"text": ["bez sieci"]}]
    ask(win, "x")                                                # mode off
    assert wait(lambda: not win.switches.busy)
    assert "turned off" in win.chats.session.messages[2]["content"]
    assert all(t["function"]["name"] != "web_fetch" for t in H.log[0][1]["tools"])
    win.cfg.data["web"] = {"mode": "allowed", "allowed": ["ok.com"], "searx": ""}
    H.script = [fetch("https://a.com/"), {"text": ["nie"]}]
    ask(win, "y")
    assert wait(lambda: not win.switches.busy) and win.ui.ask.isHidden()
    assert "not on the user's list" in [m for m in win.chats.session.messages if m["role"] == "tool"][-1]["content"]
    win.cfg.data["web"]["mode"] = "ask"
    H.script = [fetch("https://a.com/")]
    ask(win, "z")
    assert wait(lambda: win.outside.web_call is not None)
    win.answers.stop_generation()
    assert not win.switches.busy and win.ui.ask.isHidden()
    assert "cancelled" in win.chats.session.messages[-1]["content"]


def test_remote_validation():
    for bad in ({"url": "", "model": "m"}, {"url": "http://api.example.com/v1", "model": "m"}, {"url": "ftp://x", "model": "m"}):
        with pytest.raises(ValueError):
            remote.endpoint(bad)
    e = remote.endpoint({"url": "https://api.example.com/v1/", "model": "m", "key": "k"})
    assert e["path"] == "/v1/chat/completions" and e["port"] == 443 and e["headers"]["Authorization"] == "Bearer k"
    assert remote.endpoint({"url": "http://192.168.1.10:8000/v1", "model": "m"})["tls"] is False


def test_remote_model_needs_confirmation_and_no_local_server(env, site):
    win, proj, H = env
    win.server.state = srv.STOPPED
    win.cfg.data["remote"] = {"url": site + "/v1", "model": "duzy", "key": "tajny", "context": 32768}
    win.models._update_option_chips()
    assert not win.ui.where_box.isHidden()
    win.ui.where_box.setCurrentIndex(1)
    win.models._where_picked(1)
    assert not win.switches.use_remote and not win.ui.ask.isHidden()         # still local until confirmed
    win.ui.ask.buttons[0].click()
    assert win.switches.use_remote
    ask(win, "hej")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "z sieci")
    path, headers, body = Site.log[0]
    assert path == "/v1/chat/completions" and headers["Authorization"] == "Bearer tajny" and body["model"] == "duzy"
    assert not {"cache_prompt", "id_slot", "top_k", "min_p"} & set(body) and win.server.state == srv.STOPPED


def test_commands_and_skills(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "p"
    (root / ".claude/commands").mkdir(parents=True)
    (root / ".claude/commands/napraw.md").write_text("---\ndescription: d\n---\nNapraw błąd: $ARGUMENTS\n")
    (root / ".claude/skills/styl").mkdir(parents=True)
    (root / ".claude/skills/styl/SKILL.md").write_text("---\nname: styl\ndescription: zasady\n---\nTaby zakazane.\n")
    (tmp_path / "secret.md").write_text("TAJNE")
    (root / ".claude/commands/link.md").symlink_to(tmp_path / "secret.md")
    c = plugins.commands(root)
    assert set(c) == {"napraw"} and c["napraw"]["description"] == "d"
    assert plugins.expand("/napraw skok", c) == ("Napraw błąd: skok", "napraw")
    assert plugins.expand("/nie ma", c) == ("/nie ma", "") and plugins.expand("a /napraw", c)[1] == ""
    assert plugins.skills(root)["styl"]["body"].strip() == "Taby zakazane."


def test_command_and_skill_in_window(env):
    win, proj, H = env
    (proj.root / ".claude/commands").mkdir(parents=True)
    (proj.root / ".claude/commands/testuj.md").write_text("Sprawdź $ARGUMENTS dokładnie")
    (proj.root / ".claude/skills/s1").mkdir(parents=True)
    (proj.root / ".claude/skills/s1/SKILL.md").write_text("---\nname: s1\ndescription: opis\n---\nINSTRUKCJA\n")
    win.ui.input.insertPlainText("/tes")
    assert win.ui.mentions.item(0).text() == "/testuj"
    win.composer._insert_mention("/testuj")
    win.ui.input.insertPlainText("skok")
    H.script = [{"tool_calls": [{"name": "use_skill", "arguments": {"name": "s1"}}]}, {"text": ["ok"]}]
    win.chats.send()
    assert wait(lambda: not win.switches.busy)
    first = H.log[0][1]["messages"]
    assert first[-1]["content"] == "Sprawdź skok dokładnie" and "- s1: opis" in first[0]["content"]
    assert any("INSTRUKCJA" in m["content"] for m in win.chats.session.messages if m["role"] == "tool")
    assert "/testuj skok" in win.ui.chat.toPlainText()


def test_tests_never_run_by_themselves_after_web(env):
    win, proj, H = env
    win.cfg.data["commands"][str(proj.root)] = {"test": "touch ran.txt"}
    win.offers.auto_check = "test"
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "Move", "new_str": "Run"}}]},
                {"text": ["ok"]}]
    ask(win, "x")
    assert wait(lambda: win.agent.awaiting is not None)
    win.chats.session.data["web"] = True
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy and not win.ui.ask.isHidden())
    assert not (proj.root / "ran.txt").exists() and win.ui.ask.check.isHidden()

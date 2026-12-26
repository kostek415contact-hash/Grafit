"""Plugin programs: sandbox, consent, MCP over stdio and HTTP, hooks in the tool loop."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from grafit.extensions import plugins, ext_config, mcp, sandbox
from grafit.core.config import Config
from .test_agent import ask, env, roles, wait  # noqa: F401

needs_box = pytest.mark.skipif(not sandbox.can_sandbox(), reason="no working bwrap")


def make_plugin(monkeypatch, tmp_path, servers=None, hooks=None) -> str:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    pid = "m--demo"
    root = plugins.installed_dir() / pid
    (root / "files" / "hooks").mkdir(parents=True)
    (root / "plugin.json").write_text(json.dumps({"name": "demo", "description": "d", "market": "a/b"}))
    (root / "files" / "server.py").write_text((Path(__file__).parent / "fake_mcp.py").read_text())
    if servers:
        (root / "files" / ".mcp.json").write_text(json.dumps({"mcpServers": servers}))
    if hooks:
        (root / "files" / "hooks" / "hooks.json").write_text(json.dumps({"hooks": hooks}))
    return pid


def local_server(home: str) -> dict:
    return {"probe": {"command": "python3", "args": ["${CLAUDE_PLUGIN_ROOT}/server.py"],
                      "env": {"TOKEN": "${API_TOKEN}", "REAL_HOME": home}}}


def test_nothing_runs_until_switched_on_and_again_after_a_change(monkeypatch, tmp_path):
    pid = make_plugin(monkeypatch, tmp_path, local_server("/nowhere"))
    cfg = Config(tmp_path / "c.json")
    assert ext_config.active(cfg) == ([], [])
    ext_config.allow(cfg, pid, server="probe")
    assert [s[:2] for s in ext_config.active(cfg)[0]] == [(pid, "probe")]
    (plugins.installed_dir() / pid / "files" / "server.py").write_text("print('new code')")
    assert ext_config.active(cfg) == ([], [])
    assert ext_config.variables(ext_config.declared(pid)["servers"]) == ["API_TOKEN"]


@needs_box
def test_local_server_is_boxed(monkeypatch, tmp_path):
    home = tmp_path / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "id").write_text("key")
    project = home / "game"
    project.mkdir()
    (project / "Main.unity").write_text("scene")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GRAFIT_SECRET", "do-not-pass")
    pid = make_plugin(monkeypatch, tmp_path / "home", local_server(str(home)))
    spec = ext_config.declared(pid)["servers"]["probe"]
    server = mcp.Server(pid, "probe", spec, {"API_TOKEN": "abc"}, str(project))
    try:
        server.start(20)
        assert [t["name"] for t in server.tools] == ["probe"]
        seen = json.loads(server.call("probe", {"path": str(project / "Main.unity")}, 20))
    finally:
        server.close()
    assert seen == {"env": "abc", "secret": "", "write": "refused", "ssh": False}
    assert (project / "Main.unity").read_text() == "scene"


class Web(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Web.seen.append((m.get("method"), self.headers.get("Authorization"), self.headers.get("Mcp-Session-Id")))
        if "id" not in m:
            self.send_response(202)
            self.end_headers()
            return
        result = {"tools": [{"name": "ask"}]} if m["method"] == "tools/list" else \
            {"content": [{"type": "text", "text": "answer"}]}
        body = "event: message\ndata: %s\n\n" % json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Mcp-Session-Id", "s1")
        self.end_headers()
        self.wfile.write(body.encode())


@pytest.fixture
def web():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Web)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    Web.seen = []
    yield "http://127.0.0.1:%d/mcp" % httpd.server_address[1]
    httpd.shutdown()


def test_model_uses_a_web_server_only_with_consent(env, web, monkeypatch, tmp_path):
    win, proj, H = env
    pid = make_plugin(monkeypatch, tmp_path, {"docs": {"type": "http", "url": web,
                                                       "headers": {"Authorization": "Bearer ${KEY}"}}})
    win.cfg.data["plugin_env"] = {pid: {"KEY": "k1"}}
    ext_config.allow(win.cfg, pid, server="docs")
    H.script = [{"tool_calls": [{"name": "mcp__docs__ask", "arguments": {}}]}, {"text": ["ok"]}]
    ask(win, "zapytaj")
    assert wait(lambda: win.plugins.mcp_call is not None and not win.ui.ask.isHidden())
    assert not any(m == "tools/call" for m, _a, _s in Web.seen)
    win.plugins._mcp_go()
    assert wait(lambda: not win.switches.busy and roles(win)[-1] == "assistant" and win.chats.session.messages[-1]["content"] == "ok")
    assert win.chats.session.messages[2]["content"] == "answer" and win.switches.web_tainted
    assert ("tools/call", "Bearer k1", "s1") in Web.seen
    reqs = [b for path, b in H.log if path == "/v1/chat/completions"]
    assert any(t["function"]["name"] == "mcp__docs__ask" for t in reqs[0]["tools"])


@needs_box
def test_hooks_add_context_block_tools_and_report_back(env, monkeypatch, tmp_path):
    win, proj, H = env

    def hook(command, matcher=""):
        return [{"matcher": matcher, "hooks": [{"type": "command", "command": command}]}]
    pid = make_plugin(monkeypatch, tmp_path, hooks={
        "UserPromptSubmit": hook("echo use-tabs"),
        "PreToolUse": hook("echo not-that-file >&2; exit 2", "Read"),
        "PostToolUse": hook("""echo '{"hookSpecificOutput": {"additionalContext": "checked"}}'""", "LS")})
    ext_config.allow(win.cfg, pid, hooks=True)
    H.script = [{"tool_calls": [{"name": "read_file", "arguments": {"path": "Assets/Scripts/Player.cs"}},
                                {"name": "list_dir", "arguments": {}}]}, {"text": ["done"]}]
    ask(win, "start")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1]["content"] == "done", 20)
    assert "use-tabs" in win.chats.session.messages[0]["content"] and win.chats.session.messages[0]["display"] == "start"
    read, listed = [m for m in win.chats.session.messages if m["role"] == "tool"]
    assert "not-that-file" in read["content"] and "class" not in read["content"]
    assert listed["content"].endswith("[Plugin hook]\nchecked")

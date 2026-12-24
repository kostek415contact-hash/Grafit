import json
from grafit.client import iter_sse, chat_body, completion_body
from grafit.config import Config, DEFAULT_PROFILE
from grafit.sessions import Session, SessionStore
from grafit.textfmt import md_to_html


def test_iter_sse():
    lines = [b"data: {\"a\": 1}\n", b"\n", b": comment\n", b"data: not json\n", b"data: {\"b\": 2}\n", b"data: [DONE]\n", b"data: {\"c\": 3}\n"]
    assert list(iter_sse(lines)) == [{"a": 1}, {"b": 2}]


def test_bodies():
    p = dict(DEFAULT_PROFILE, max_tokens=0)
    b = chat_body([{"role": "user", "content": "x"}], p)
    assert b["stream"] and "max_tokens" not in b and b["top_k"] == 40
    assert completion_body("hi", p)["n_predict"] == -1
    assert completion_body("hi", dict(p, max_tokens=64))["n_predict"] == 64


def test_session_roundtrip_and_partial(tmp_path):
    store = SessionStore(tmp_path)
    s = Session.new()
    s.add_user("Napisz funkcję\ndrugi wiersz")
    s.start_assistant()
    s.append_assistant("content", "def f():")
    s.append_assistant("reasoning", "hmm")
    assert s.has_partial and s.partial_text() == "def f():"
    assert s.api_messages() == [{"role": "user", "content": "Napisz funkcję\ndrugi wiersz"}]
    assert s.title == "Napisz funkcję"
    store.save(s)
    s2 = store.load(s.id)
    assert s2.has_partial and s2.messages[-1]["reasoning"] == "hmm"
    assert store.list_meta()[0]["partial"] is True
    s2.finish()
    assert not s2.has_partial
    assert s2.api_messages()[-1]["role"] == "assistant"
    store.delete(s.id)
    assert store.list_meta() == []


def test_drop_empty_partial():
    s = Session.new()
    s.add_user("a")
    s.start_assistant()
    s.drop_empty_partial()
    assert len(s.messages) == 1


def test_config_merge_and_save(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"profiles": [{"name": "X", "ctx": 4096}], "active_profile": 5}))
    c = Config(p)
    assert c.active_profile()["ctx"] == 4096 and c.active_profile()["port"] == 8080
    assert c.active_index == 0
    c.active_profile()["ctx"] = 8192
    c.save()
    assert Config(p).active_profile()["ctx"] == 8192


def test_md_to_html():
    h = md_to_html("a <b> `x` **y**\n```py\nprint(1 < 2)\n```\nkoniec")
    assert "&lt;b&gt;" in h and "<code>x</code>" in h and "<b>y</b>" in h
    assert '<pre class="code">print(1 &lt; 2)</pre>' in h
    unclosed = md_to_html("```py\nx = 1")
    assert '<pre class="code">x = 1</pre>' in unclosed

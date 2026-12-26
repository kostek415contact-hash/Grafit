import re
import json
from grafit.llm.client import iter_sse, chat_body, continue_body
from grafit.core.config import Config, DEFAULT_PROFILE
from grafit.chat.sessions import Session, SessionStore
from grafit.ui.textfmt import md_to_html


def test_iter_sse():
    lines = [b"data: {\"a\": 1}\n", b"\n", b": comment\n", b"data: not json\n", b"data: {\"b\": 2}\n", b"data: [DONE]\n", b"data: {\"c\": 3}\n"]
    assert list(iter_sse(lines)) == [{"a": 1}, {"b": 2}]


def test_bodies():
    p = dict(DEFAULT_PROFILE, max_tokens=0)
    b = chat_body([{"role": "user", "content": "x"}], p)
    assert b["stream"] and "max_tokens" not in b and b["top_k"] == 40
    c = continue_body([{"role": "user", "content": "x"}], {"content": "", "reasoning": "hm"}, p, [{"t": 1}])
    assert c["messages"][-1] == {"role": "assistant", "content": "", "reasoning_content": "hm"}
    assert c["tools"] == [{"t": 1}] and c["continue_final_message"] is True and c["add_generation_prompt"] is False


def test_session_roundtrip_and_partial(tmp_path):
    store = SessionStore(tmp_path)
    s = Session.new()
    s.add_user("Napisz funkcję\ndrugi wiersz")
    s.start_assistant()
    s.append_assistant("content", "def f():")
    s.append_assistant("reasoning", "hmm")
    assert s.has_partial and s.partial_answer() == {"content": "def f():", "reasoning": "hmm"}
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
    assert '<pre class="code">print(1 &lt; 2)</pre>' in re.sub(r"</?span[^>]*>", "", h)
    unclosed = md_to_html("```py\nx = 1")
    assert '<pre class="code">x = 1</pre>' in re.sub(r"</?span[^>]*>", "", unclosed)


def test_broken_tool_arguments_do_not_reach_the_server():
    s = Session.new()
    s.add_user("a")
    for raw in ('{"path": "x"', "", "[1]", '{"path": "x"}'):
        s.start_assistant()
        s.append_assistant("reasoning", "think")
        s.set_tool_calls([{"id": "1", "type": "function", "function": {"name": "read_file", "arguments": raw}}])
        s.add_tool_result(s.messages[-1]["tool_calls"][0]["id"], "read_file", "r", "r")
    sent = [m for m in s.api_messages() if m.get("tool_calls")]
    assert [m["tool_calls"][0]["function"]["arguments"] for m in sent] == ["{}", "{}", "{}", '{"path": "x"}']
    assert all(m["reasoning_content"] == "think" for m in sent)          # still inside the same turn
    assert s.messages[1]["tool_calls"][0]["function"]["arguments"] == '{"path": "x"'   # history untouched
    s.add_user("b")
    assert not any("reasoning_content" in m for m in s.api_messages())

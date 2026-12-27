"""What is sent keeps its beginning from one request to the next, so the server does not read it again."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from grafit.chat.sessions import Session, trim_tool_results
from grafit.core.config import DEFAULT_PROFILE
from grafit.llm.client import chat_body
from .test_agent import app, env, ask  # noqa: F401


def chat():
    s = Session.new("p")
    s.add_user("one")
    s.messages.append({"role": "assistant", "content": "first", "reasoning": "long thought " * 20})
    s.add_user("two")
    s.start_assistant()
    return s


def test_a_new_message_only_adds_to_what_was_sent():
    s = chat()
    before = Session.new("p")
    before.add_user("one")
    before.messages.append(dict(s.messages[1]))
    sent = before.api_messages(10 ** 6, True)
    assert s.api_messages(10 ** 6, True)[:2] == sent and sent[1]["reasoning_content"]
    assert "reasoning_content" not in s.api_messages(10 ** 6, False)[1]


def test_old_thinking_is_the_first_thing_dropped():
    msgs = chat().api_messages(0, True)
    assert trim_tool_results(msgs, 100, turn=2) == 1
    assert "reasoning_content" not in msgs[1] and msgs[1]["content"] == "first"


def test_the_template_is_told_to_keep_it():
    p = dict(DEFAULT_PROFILE)
    assert chat_body([], {**p, "keep_thinking": True})["chat_template_kwargs"] == {"preserve_thinking": True}
    assert chat_body([], {**p, "keep_thinking": True, "no_think": True})["chat_template_kwargs"] == {
        "enable_thinking": False, "preserve_thinking": True}
    assert "chat_template_kwargs" not in chat_body([], p)


def test_changed_notes_do_not_change_the_start_of_the_chat(env):
    win, proj, H = env
    (proj.root / "ROADMAP.md").write_text("- [ ] first\n")
    H.script = [{"text": ["a"]}, {"text": ["b"]}, {"text": ["c"]}]
    ask(win, "one")
    first = win.answers._system_prompt()
    (proj.root / "ROADMAP.md").write_text("- [x] first\n- [ ] second\n")
    assert win.answers._system_prompt() == first and "second" not in first
    win.cfg.data["keep_prefix"] = False
    assert "second" in win.answers._system_prompt()
    win.cfg.data["keep_prefix"] = True
    win.chats.session.data["summary"] = {"text": "x", "upto": 1}       # compaction: read anew anyway
    assert "second" in win.answers._system_prompt()


def test_the_summary_is_asked_at_the_end_of_the_cached_chat(monkeypatch):
    """A separate transcript made the server read tens of thousands of tokens again."""
    from grafit.llm import engine
    sent, answers = [], ["short"]

    def post(_h, _p, _path, body, _t):
        sent.append(body)
        return {"choices": [{"message": {"content": answers.pop(0)}}]}
    monkeypatch.setattr(engine, "post", post)
    history = [{"role": "system", "content": "s"}, {"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
    warm = {"messages": history, "tools": [{"type": "function"}], "keep": True}
    got = []
    w = engine.SummaryWorker("h", 1, "transcript", warm=warm)
    w.done.connect(lambda text, error: got.append(text))
    w.run()
    assert got == ["short"] and sent[0]["messages"][:3] == history and sent[0]["tools"] == warm["tools"]
    assert sent[0]["chat_template_kwargs"] == {"enable_thinking": False, "preserve_thinking": True}
    sent.clear(), got.clear(), answers.extend(["", "from the transcript"])     # e.g. it wanted a tool
    w.run()
    assert got == ["from the transcript"] and "transcript" in sent[1]["messages"][0]["content"]


def test_messages_up_to_a_point_are_the_ones_sent_before():
    from grafit.chat.sessions import Session
    chat = Session.new("p")
    chat.add_user("one")
    chat.messages.append({"role": "assistant", "content": "two", "reasoning": "r"})
    before = chat.api_messages(10_000)
    chat.add_user("three")
    assert chat.api_messages(10_000, upto=len(chat.messages) - 1) == before


def test_the_context_counter_moves_while_the_model_works(env):
    win, _proj, _H = env
    win.server.n_ctx = 100_000
    win.answers.on_progress({"total": 40_000, "processed": 100, "cache": 0})
    assert "40.0k" in win.ui.lbl_ctx.text()
    win.models._update_ctx(2_000)
    assert "42.0k" in win.ui.lbl_ctx.text()

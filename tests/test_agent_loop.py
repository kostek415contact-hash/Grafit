"""The tool loop on its own: no window, no model."""
import json

from grafit.agent import builtin, policy, request
from grafit.agent.loop import ToolLoop
from grafit.agent.prompts import MAX_STEPS
from grafit.workspace.project import Project
from grafit.workspace.tool_types import PendingEdit
from grafit.workspace.tools import ToolBox


class Host:
    def __init__(self, wait_for=()):
        self.waiting, self.planning, self.wait_for = False, False, wait_for
        self.ran, self.answers, self.halted, self.done = [], [], "", 0

    def answer(self, call, text, status):
        self.answers.append(text)

    def halt(self, why):
        self.halted = why

    def run(self, call, name, args):
        self.ran.append(name)
        self.waiting = name in self.wait_for
        return self.waiting

    def tools_done(self):
        self.done += 1


def call(name, args=None, cid="c"):
    return {"id": cid, "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args or {})}}


def test_calls_run_in_order_and_the_loop_waits_for_the_user():
    host = Host(wait_for=("edit_file",))
    loop = ToolLoop(host)
    loop.start([call("read_file", {"path": "a"}), call("edit_file"), call("search")])
    assert host.ran == ["read_file", "edit_file"] and not host.done and loop.steps == 1
    host.waiting = False                       # the user decided
    loop.advance()
    assert host.ran[-1] == "search" and host.done == 1


def test_broken_and_repeated_calls():
    host = Host()
    loop = ToolLoop(host)
    loop.start([call("read_file", "{nie json")])
    assert "valid JSON" in host.answers[-1] and not host.ran
    loop.start([call("search", {"q": "x"}) for _ in range(6)])
    assert len(host.ran) == 2 and loop.cancelled and host.halted      # third and fourth are refused, fifth stops
    assert not loop.queue and len(host.answers) == 1 + 4 and host.done == 2
    loop.reset()
    assert not loop.cancelled and not loop.steps


def test_plan_mode_only_reads():
    host = Host()
    host.planning = True
    ToolLoop(host).start([call("edit_file"), call("read_file")])
    assert host.ran == ["read_file"] and "plan mode" in host.answers[0]


def test_a_call_put_back_by_a_hook_is_not_counted_twice():
    host = Host()
    loop = ToolLoop(host)
    one = call("search", {"q": "x"})
    loop.start([one])
    for _ in range(5):
        loop.put_back(one)
        loop.advance()
    assert not loop.cancelled
    loop.steps = MAX_STEPS
    assert loop.over_limit


def test_file_tools_answer_or_wait_for_a_decision(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    box = ToolBox(Project(tmp_path))
    text, _status = builtin.run("read_file", {"path": "a.py"}, box, None)
    assert "x = 1" in text
    edit = builtin.run("edit_file", {"path": "a.py", "old_str": "x = 1", "new_str": "x = 2"}, box, None)
    assert isinstance(edit, PendingEdit)
    assert builtin.run("read_file", {"path": "../x"}, box, None)[0].startswith("Error:")
    assert builtin.run("read_file", {}, None, None)[0] == "Error: No project is open."


def test_web_needs_consent():
    ask = {"mode": "ask", "allowed": ["docs.python.org"]}
    assert policy.web_request("web_fetch", {"url": "https://example.com"}, ask, 1)[0] == "ask"
    assert policy.web_request("web_fetch", {"url": "https://docs.python.org/3/"}, ask, 1) == ("run",)
    only = dict(ask, mode="allowed")
    assert policy.web_request("web_fetch", {"url": "https://example.com"}, only, 1)[0] == "answer"
    assert policy.web_request("web_fetch", {"url": "https://example.com"}, {"mode": "off"}, 1)[0] == "answer"


def test_plan_prompt_is_added_once():
    out = request.with_plan_prompt([{"role": "system", "content": "a"}, {"role": "user", "content": "b"}])
    assert "PLAN MODE" in out[0]["content"] and len(out) == 2
    assert request.with_plan_prompt([])[0]["role"] == "system"

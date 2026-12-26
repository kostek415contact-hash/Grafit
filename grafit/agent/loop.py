"""The tool loop: takes the model's calls one by one and stops it when it goes in circles.

The loop knows nothing about the window. Its host answers five questions:
  waiting                     is a call still waiting for the user?
  planning                    is plan mode on?
  answer(call, text, status)  keep the result of a call
  halt(message)               tell the user why the loop stopped
  run(call, name, args)       carry the call out; True when the loop has to wait for the outcome
and is told tools_done() when nothing is left."""
import json

from ..core.i18n import tr
from .prompts import MAX_STEPS, PLAN_TOOLS


class ToolLoop:
    def __init__(self, host):
        self.host = host
        self.queue = []
        self.reset()

    def reset(self):
        """A new request of the user."""
        self.steps, self.recent, self.cancelled = 0, [], False
        self.halted = ""                    # why the loop stopped itself; empty when the user did
        self.wrapped = False                # the summary was asked for: no more tools
        self.noted = False                  # the project notes were asked for
        self.passed = set()                  # calls that plugin hooks have already let through
        self.followups = []                  # finished calls whose PostToolUse hooks still have to run

    @property
    def over_limit(self) -> bool:
        return self.steps >= MAX_STEPS

    def start(self, calls: list):
        """One more round of calls from the model."""
        self.queue = list(calls)
        self.steps += 1
        self.advance()

    def advance(self):
        while self.queue and not self.host.waiting and not self.cancelled:
            call = self.queue.pop(0)
            args = self._checked(call)
            if args is not None and self.host.run(call, call["function"]["name"], args):
                return
        if not self.queue and not self.host.waiting:
            self.host.tools_done()

    def put_back(self, call: dict):
        """Run this call next (a hook looked at it first); it must not count twice."""
        self.passed.add(call["id"])
        self.queue.insert(0, call)
        self.recent = self.recent[:-1]

    def _checked(self, call: dict):
        """The arguments of a call that may run, or None when it was refused and already answered."""
        name = call["function"]["name"]
        raw = call["function"]["arguments"] or ""
        try:
            args = json.loads(raw) if raw.strip() else {}
            if not isinstance(args, dict):
                raise ValueError
        except ValueError:
            self.recent.append((name, "broken arguments"))
            if self.recent[-6:].count((name, "broken arguments")) >= 5:
                return self._stop(call, "Error: repeated broken call.",
                                  tr("Model 5 razy podał błędne argumenty narzędzia. Zatrzymano."))
            return self._refuse(call, "Error: the arguments were not a valid JSON object. "
                                      "Call the tool again with valid JSON.", tr("błąd argumentów"))
        key = (name, json.dumps(args, sort_keys=True))
        self.recent.append(key)
        if self.recent[-6:].count(key) >= 5:
            return self._stop(call, "Error: repeated call.",
                              tr("Wykryto pętlę (to samo wywołanie 5 razy). Zatrzymano."))
        again = 0                               # the same read since the last change, also between other reads
        for past in reversed(self.recent):
            if past[0] not in PLAN_TOOLS:
                break
            again += past == key
        if again >= 5:
            return self._stop(call, "Error: repeated reading.",
                              tr("Wykryto pętlę (to samo czytane w kółko). Zatrzymano."))
        if name in PLAN_TOOLS and again >= 3:
            return self._refuse(call, "Error: you have read exactly this several times and changed nothing since. "
                                      "Do not read it again: make the change now with what you know, or say what "
                                      "stops you.", tr("powtórzone wywołanie"))
        if self.recent[-3:].count(key) == 3:
            return self._refuse(call, "Error: you already made this exact call. Change your approach "
                                      "or answer with what you know.", tr("powtórzone wywołanie"))
        if self.host.planning and name not in PLAN_TOOLS:
            return self._refuse(call, "Error: plan mode is on, nothing may be changed yet. Answer with the plan.",
                                tr("odmówiono: tryb planu"))
        return args

    def _refuse(self, call, text, status):
        self.host.answer(call, text, status)

    def _stop(self, call, text, why):
        self.host.answer(call, text, tr("pętla"))
        for rest in self.queue:              # every call needs an answer, or the request never ends
            self.host.answer(rest, "Error: stopped.", tr("pętla"))
        self.queue.clear()
        self.cancelled, self.halted = True, why
        self.host.halt(why)

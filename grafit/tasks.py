"""Checkbox tasks in ROADMAP.md: the single source of the task list."""
import re

_BOX = re.compile(r"^(\s*[-*]\s+\[)([ xX])(\]\s+)(.*)$")
_NOW = ("teraz", "now", "current", "w trakcie")


def _current_section(lines):
    for i, l in enumerate(lines):
        if l.startswith("## ") and l[3:].strip().lower().startswith(_NOW):
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
            return i, end
    return None


def parse(text: str) -> list:
    """[(line index, done, title)] from the current section, or the whole file without one."""
    lines = text.splitlines()
    sec = _current_section(lines)
    rng = range(sec[0] + 1, sec[1]) if sec else range(len(lines))
    out = []
    for i in rng:
        m = _BOX.match(lines[i])
        if m and not m.group(4).startswith("("):
            out.append((i, m.group(2) != " ", m.group(4).strip()))
    return out


def set_done(text: str, line: int, done: bool) -> str:
    lines = text.split("\n")
    lines[line] = _BOX.sub(lambda m: m.group(1) + ("x" if done else " ") + m.group(3) + m.group(4),
                           lines[line].rstrip("\r")) + ("\r" if lines[line].endswith("\r") else "")
    return "\n".join(lines)


def update(text: str, add=(), done=()) -> str:
    """Mark tasks done (by title) and append new ones to the current section."""
    for title in done:
        for i, was, name in parse(text):
            if not was and name.casefold() == str(title).strip().casefold():
                text = set_done(text, i, True)
                break
    have = {name.casefold() for _, _, name in parse(text)}
    new = []
    for t in add:
        t = " ".join(str(t).split())
        if t and t.casefold() not in have:
            new.append("- [ ] " + t)
            have.add(t.casefold())
    if not new:
        return text
    lines = text.split("\n")
    sec = _current_section(lines)
    if not sec:
        lines += ["", "## Teraz"]
        sec = (len(lines) - 1, len(lines))
    at = sec[1]
    while at - 1 > sec[0] and not lines[at - 1].strip():
        at -= 1
    lines[at:at] = new
    return "\n".join(lines).rstrip("\n") + "\n"

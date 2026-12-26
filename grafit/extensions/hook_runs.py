"""Plugin hooks: commands run before and after the model's tools."""
import json
import re
import subprocess
from pathlib import Path

from ..core.i18n import tr
from . import ext_config, mcp, sandbox


# ---------- hooks
def hook_input(name: str, args: dict, root: str) -> tuple:
    """(tool name, tool input) as hooks expect them."""
    shown = ext_config.HOOK_NAMES.get(name, name)
    data = dict(args)
    if "path" in data and root:
        data["file_path"] = str(Path(root) / str(data.pop("path")))
    if name == "edit_file":
        data["old_string"], data["new_string"] = data.pop("old_str", ""), data.pop("new_str", "")
    return shown, data


def matches(matcher: str, tool: str) -> bool:
    if matcher in ("", "*"):
        return True
    try:
        return bool(re.fullmatch(matcher, tool))
    except re.error:
        return False


def has_hooks(hooks: list, event: str, tool: str = "") -> bool:
    return any(not tool or matches(m, tool) for _pid, table in hooks for m, _c, _t in table.get(event, []))


def run_hooks(hooks: list, event: str, payload: dict, project: str) -> tuple:
    """(why it is blocked, "" if not; text for the model; problems for the user)."""
    block, context, problems = "", [], []
    tool = payload.get("tool_name", "")
    data = json.dumps(dict(payload, hook_event_name=event, cwd=project)).encode()
    for pid, table in hooks:
        for matcher, command, limit in table.get(event, []):
            if tool and not matches(matcher, tool):
                continue
            try:
                cmd, env = sandbox.sandbox(["/bin/sh", "-c", command], pid, project, {}, network=False)
                done = subprocess.run(cmd, env=env, input=data, capture_output=True, timeout=limit)
            except (mcp.ExtError, OSError, subprocess.TimeoutExpired) as e:
                problems.append("hook %s: %s" % (pid, tr("przekroczył czas") if isinstance(
                    e, subprocess.TimeoutExpired) else e))
                continue
            out = done.stdout.decode("utf-8", "replace").strip()[:4000]
            err = done.stderr.decode("utf-8", "replace").strip()[:2000]
            if done.returncode == 2:
                block = block or err or "blocked by a plugin hook"
                continue
            if done.returncode != 0:
                problems.append(tr("hook %s: kod %d %s") % (pid, done.returncode, err[-150:]))
                continue
            try:
                got = json.loads(out) if out.startswith("{") else None
            except ValueError:
                got = None
            if got is None:
                if event in ("SessionStart", "UserPromptSubmit") and out:
                    context.append(out)
                continue
            special = got.get("hookSpecificOutput") if isinstance(got.get("hookSpecificOutput"), dict) else {}
            # "allow" is ignored on purpose: a plugin cannot skip the user's approval
            if got.get("decision") == "block" or special.get("permissionDecision") == "deny":
                block = block or str(got.get("reason") or special.get("permissionDecisionReason")
                                     or "blocked by a plugin hook")[:2000]
            for text in (special.get("additionalContext"), got.get("systemMessage")):
                if text:
                    context.append(str(text)[:4000])
    return block, "\n".join(context), problems

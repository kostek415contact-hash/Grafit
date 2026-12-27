"""What goes to the model with one request: the system prompt and the tools it may call."""
from ..extensions import agents, plugins, web, mcp
from ..modes import props, uimode, workkind
from ..modes.pcb import check as kicad
from ..modes.pcb import design as pcb
from ..modes.pcb import symbols
from ..workspace import docs
from ..workspace.project import is_unity
from . import ask
from .prompts import PLAN_PROMPT, PLAN_TOOLS, TOOLS_PROMPT

KIND_PROMPTS = {workkind.PROP: props.PROP_PROMPT, workkind.UI: uimode.UI_PROMPT, workkind.PCB: pcb.PCB_PROMPT}


def system_prompt(base: str, project, tools_on: bool, kind: int, project_key, notes=None) -> str:
    parts = [base]
    if project:
        if tools_on:
            parts.append(TOOLS_PROMPT)
        if is_unity(project.root):
            parts.append("This is a Unity project: scenes, prefabs, .meta and .asset files and "
                         "ProjectSettings are blocked; ask the user to change them in the Unity Editor.")
        parts.append("Project: %s (%s)." % (project.name, project.kind))
        text = docs.context(project) if notes is None else notes
        if text:
            parts.append(text)
        if kind in KIND_PROMPTS:
            parts.append(KIND_PROMPTS[kind])
        design = docs.find(project.root, docs.DESIGN)
        if design and tools_on:
            parts.append("Change %s only when a game mechanic changes; the user is asked before it is saved." % design.name)
        if project.rules.get("docs"):
            parts.append("After finishing a task, update ROADMAP.md with edit_file. "
                         "API_SUMMARY.md is updated automatically; never edit it.")
    found = plugins.skills(project_key)
    if found:
        parts.append("Skills you can load with use_skill(name):\n" +
                     "\n".join("- %s: %s" % (n, s["description"]) for n, s in sorted(found.items())))
    return "\n\n".join(x for x in parts if x)


def tool_list(cfg: dict, toolbox, mcp_servers: list, kind: int, project_key, planning: bool) -> tuple:
    """(schemas for the model, table of the MCP tools among them)."""
    tools_on = cfg.get("tools_on", True)
    tools = list(toolbox.schemas()) if toolbox and tools_on else []
    if cfg["web"].get("mode", "off") != "off":
        tools += web.SCHEMAS
    table = {}
    if tools_on:
        if toolbox:
            tools.append(ask.SCHEMA)
        if plugins.skills(project_key):
            tools.append(plugins.SKILL_SCHEMA)
        extra, table = mcp.schemas(mcp_servers, cfg.get("mcp_off"))
        tools += extra
        found = agents.agents(project_key)
        if found and toolbox:
            tools.append(agents.schema(found))
        if toolbox and kind == workkind.PCB and symbols.symbol_dirs():
            tools.append(symbols.SCHEMA)
        if toolbox and kind == workkind.PCB and kicad.find_cli():
            tools.append(kicad.SCHEMA)
    if planning:
        tools = [t for t in tools if t["function"]["name"] in PLAN_TOOLS]
    return tools, table


def with_plan_prompt(messages: list) -> list:
    if messages and messages[0]["role"] == "system":
        return [dict(messages[0], content=messages[0]["content"] + "\n\n" + PLAN_PROMPT)] + messages[1:]
    return [{"role": "system", "content": PLAN_PROMPT}] + messages

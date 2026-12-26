"""The tools as the model is told about them, and one line that describes a call."""
from ..core.i18n import tr


def describe_call(name: str, args: dict) -> str:
    p = args.get("path", "") if isinstance(args, dict) else ""
    if name == "read_file":
        rng = ""
        if args.get("start_line"):
            rng = " %s–%s" % (args.get("start_line"), args.get("end_line", "…"))
        return tr("czytam %s%s") % (p, rng)
    if name == "search":
        return tr("szukam „%s”%s") % (args.get("pattern", ""), tr(" w ") + p if p and p != "." else "")
    if name == "list_dir":
        return tr("lista %s") % (p or ".")
    if name == "edit_file":
        return tr("edycja %s") % p
    if name == "create_file":
        return tr("nowy plik %s") % p
    if name == "find_code":
        return tr("szukam w kodzie „%s”") % args.get("query", "")
    if name == "api_summary":
        return tr("symbole %s") % (p or tr("projektu"))
    if name == "update_tasks":
        return tr("lista zadań")
    if name == "run_agent":
        return tr("pomocnik %s") % args.get("name", "")
    if name == "ask_user":
        return tr("pytanie do Ciebie")
    if name == "remember":
        return tr("zapisuję w pamięci projektu")
    if name == "kicad_pins":
        return tr("piny z KiCad: %s") % args.get("part", "")
    if name == "kicad_check":
        return tr("sprawdzam w KiCad (ERC/DRC)")
    if name == "read_log":
        return tr("czytam log projektu")
    return name
SCHEMAS = [
    {"type": "function", "function": {
        "name": "list_dir", "description": "List files and folders in a project directory.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Directory relative to the project root (default '.')"},
            "depth": {"type": "integer", "description": "1-3, default 1"}}}}},
    {"type": "function", "function": {
        "name": "api_summary",
        "description": "List classes, functions and variables with line numbers for a file or folder, without reading whole files. Use it before read_file.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File or folder, default '.'"}}}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file with line numbers. Returns up to 200 lines by default.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "start_line": {"type": "integer"}, "end_line": {"type": "integer"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "search", "description": "Search file contents with a regular expression.",
        "parameters": {"type": "object", "properties": {
            "pattern": {"type": "string"}, "path": {"type": "string", "description": "Folder or file, default '.'"},
            "glob": {"type": "string", "description": "Filter, e.g. '*.cs' or 'Assets/**/*.cs'"},
            "ignore_case": {"type": "boolean"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Replace exact text in a file. old_str must match exactly once (include enough context). The user approves each edit.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "old_str": {"type": "string"}, "new_str": {"type": "string"},
            "replace_all": {"type": "boolean"}}, "required": ["path", "old_str", "new_str"]}}},
    {"type": "function", "function": {
        "name": "create_file", "description": "Create a new file (fails if it already exists). The user approves it.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "update_tasks",
        "description": "Plan multi-step work: add tasks to ROADMAP.md and mark finished ones done.",
        "parameters": {"type": "object", "properties": {
            "add": {"type": "array", "items": {"type": "string"}},
            "done": {"type": "array", "items": {"type": "string"}, "description": "Exact task titles"}}}}},
    {"type": "function", "function": {
        "name": "remember",
        "description": "Save one lasting fact or decision about this project for future chats (not task progress). "
                       "The user approves it.",
        "parameters": {"type": "object", "properties": {
            "fact": {"type": "string", "description": "One short sentence"}}, "required": ["fact"]}}},
    {"type": "function", "function": {
        "name": "find_code",
        "description": "Find the places in the project most related to some words (class, method, topic). "
                       "Returns file and line ranges to read. Use it before reading whole files.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Words or identifiers, e.g. 'player jump ground check'"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_log",
        "description": "Read the end of the log file configured for this project, optionally filtered by regex.",
        "parameters": {"type": "object", "properties": {
            "lines": {"type": "integer", "description": "How many last lines, default 80"},
            "pattern": {"type": "string", "description": "Regex filter, e.g. 'error|warning|exception'"}}}}},
]

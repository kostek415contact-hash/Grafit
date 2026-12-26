"""Limits and texts for the model."""
MAX_STEPS = 25               # rounds of tool calls for one request
THINK_LIMIT = 6000           # tokens of thinking for one step before it is asked again without
TOOLS_PROMPT = (
    "You work inside the user's project through tools; paths are relative to the project root. "
    "Use api_summary and search to find code, and read_file (only the needed lines) before you edit a file. "
    "Make small, targeted edits with edit_file (old_str must match the file exactly and be unique). "
    "For multi-step work, plan and tick off steps with update_tasks. "
    "Every edit needs the user's approval. Do not guess file contents. When finished, summarize briefly. "
    "If a tool says a file is BLOCKED, do not work around it; tell the user."
)
PLAN_TOOLS = ("kicad_pins", "list_dir", "api_summary", "read_file", "search", "find_code", "read_log", "use_skill",
              "ask_user")
PLAN_PROMPT = ("PLAN MODE. Do not change any file. Read what you need, then answer with a short numbered plan: "
               "which files change and how, and what could go wrong. Then stop and wait.")

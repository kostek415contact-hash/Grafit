"""Limits, prompts and labels shared by the parts of the main window."""
from .. import server as srv
from ..i18n import tr

STATE_TEXT = {srv.STOPPED: tr("Zatrzymany"), srv.LOADING: tr("Ładowanie modelu…"), srv.READY: tr("Gotowy"),
              srv.STOPPING: tr("Zatrzymywanie…"), srv.ERROR: tr("Błąd")}
MAX_STEPS = 25
MAX_FIX_ROUNDS = 3
TOOLS_PROMPT = (
    "You work inside the user's project through tools; paths are relative to the project root. "
    "Use api_summary and search to find code, and read_file (only the needed lines) before you edit a file. "
    "Make small, targeted edits with edit_file (old_str must match the file exactly and be unique). "
    "For multi-step work, plan and tick off steps with update_tasks. "
    "Every edit needs the user's approval. Do not guess file contents. When finished, summarize briefly. "
    "If a tool says a file is BLOCKED, do not work around it; tell the user."
)
EDIT_STATUS = {"pending": tr("⏳ oczekuje"), "applied": tr("✓ zastosowano"), "rejected": tr("✗ odrzucono"),
               "undone": tr("↶ cofnięto"), "failed": tr("! błąd")}
PLAN_TOOLS = ("kicad_pins", "list_dir", "api_summary", "read_file", "search", "find_code", "read_log", "use_skill")
THINK_LIMIT = 6000           # tokens of thinking for one step before it is asked again without
PLAN_PROMPT = ("PLAN MODE. Do not change any file. Read what you need, then answer with a short numbered plan: "
               "which files change and how, and what could go wrong. Then stop and wait.")

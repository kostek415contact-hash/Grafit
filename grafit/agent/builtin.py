"""Tools whose answer is ready at once: pinouts, skills and the project's files."""
from ..core.i18n import tr
from ..extensions import plugins
from ..modes.pcb import symbols
from ..workspace.project import ToolError


def run(name: str, args: dict, toolbox, project_key):
    """(text, status) for the model, or a PendingEdit that waits for a decision."""
    if name == "kicad_pins":
        try:
            text = symbols.describe(str(args.get("part", ""))[:80])
        except OSError as e:
            return "Error: %s" % e, tr("błąd")
        return text, tr("znalezione") if "Pins (" in text else tr("brak w bibliotece")
    if name == "use_skill":
        found = plugins.skills(project_key).get(str(args.get("name", "")))
        if found:
            return found["body"][:8000], tr("wczytano")
        return "Error: no such skill.", tr("błąd")
    try:
        if toolbox is None:
            raise ToolError("No project is open.")
        result = toolbox.execute(name, args)
    except ToolError as e:
        blocked = str(e).startswith("BLOCKED") or "protected file" in str(e) or "read-only" in str(e)
        return "Error: %s" % e, tr("ZABLOKOWANE (plik chroniony)") if blocked else tr("błąd: %s") % str(e)[:60]
    except Exception as e:  # noqa: BLE001 - never let a tool crash the app
        return "Error: tool failed (%s)." % e, tr("błąd narzędzia")
    return result if not hasattr(result, "text") else (result.text, result.ui)

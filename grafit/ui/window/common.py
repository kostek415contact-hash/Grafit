"""Labels and limits shared by the parts of the main window."""
from ...llm import server as srv
from ...core.i18n import tr

STATE_TEXT = {srv.STOPPED: tr("Zatrzymany"), srv.LOADING: tr("Ładowanie modelu…"), srv.READY: tr("Gotowy"),
              srv.STOPPING: tr("Zatrzymywanie…"), srv.ERROR: tr("Błąd")}
MAX_FIX_ROUNDS = 3
EDIT_STATUS = {"pending": tr("⏳ oczekuje"), "applied": tr("✓ zastosowano"), "rejected": tr("✗ odrzucono"),
               "undone": tr("↶ cofnięto"), "failed": tr("! błąd")}

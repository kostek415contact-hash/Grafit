"""What needs the user's consent."""
from ..core.i18n import tr
from ..extensions import web
from ..workspace.project import ToolError


def web_request(name: str, args: dict, cfg: dict, count: int) -> tuple:
    """What to do with a web call: ("run" | "ask" | "answer", ...).

    "run": allowed. "ask": (url, host) need your consent. "answer": (text, status) go back to the model."""
    mode = cfg.get("mode", "off")
    try:
        if mode == "off":
            raise ToolError("Internet access is turned off by the user.")
        if count > web.MAX_PER_REQUEST:
            raise ToolError("Too many web requests for one task; answer with what you have.")
        url, host = web.target(name, args, cfg.get("searx", ""))
    except ToolError as e:
        return "answer", "Error: %s" % e, tr("odmowa")
    if name == "web_search" and not cfg.get("searx") and web.search_paused():
        return "answer", web.NO_SEARCH, tr("wyszukiwarka odmawia: za dużo pytań")     # no point in asking
    listed = web.host_allowed(host, cfg.get("allowed", []))
    if mode == "allowed":
        if listed or name == "web_search":
            return ("run",)
        return "answer", "Error: %s is not on the user's list of allowed domains." % host, tr("domena zabroniona")
    return ("run",) if listed else ("ask", url, host)

"""An optional network model with an OpenAI-compatible API."""
import ipaddress
import urllib.parse
from ..core.i18n import tr


def is_local(host: str) -> bool:
    if host in ("localhost",) or host.endswith(".local"):
        return True
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


def endpoint(settings: dict) -> dict:
    """Connection details, or ValueError with a message for the user."""
    url = str(settings.get("url", "")).strip().rstrip("/")
    model = str(settings.get("model", "")).strip()
    if not url or not model:
        raise ValueError(tr("Uzupełnij adres i nazwę modelu (Ustawienia → Model sieciowy)."))
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError(tr("Adres musi zaczynać się od https:// (lub http:// w sieci domowej)."))
    if p.scheme == "http" and not is_local(p.hostname):
        raise ValueError(tr("Przez internet tylko https: klucz i kod nie mogą iść otwartym tekstem."))
    headers = {}
    if settings.get("key"):
        headers["Authorization"] = "Bearer " + settings["key"].strip()
    return {"tls": p.scheme == "https", "host": p.hostname, "port": p.port or (443 if p.scheme == "https" else 80),
            "path": p.path.rstrip("/") + "/chat/completions", "headers": headers, "model": model}

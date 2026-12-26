"""The numbers under an answer: speed and what the answer cost."""
from ..core.i18n import tr


def thousands(n: int) -> str:
    return "{:,}".format(int(n)).replace(",", " ")


def speed_of(runs: list) -> float:
    """Tokens per second over all requests of one answer (0 if the server did not say)."""
    timed = [(r["tokens"], r["tps"]) for r in runs if r.get("tps") and r.get("tokens")]
    return sum(t for t, _ in timed) / sum(t / s for t, s in timed) if timed else 0.0


def stats_rows(runs: list) -> list:
    """Groups of (name, value): what one answer cost. Empty values are left out."""
    total = lambda key: sum(r.get(key, 0) for r in runs)
    prompt_s, prompt_n, speed = total("prompt_s"), total("prompt_n"), speed_of(runs)
    gen_s = sum(r.get("gen_s") or (r["tokens"] / r["tps"] if r.get("tps") else 0) for r in runs)
    drafted = total("draft_n")
    why = {"stop": tr("Koniec tury"), "length": tr("Limit długości"), "tool_calls": tr("Wywołanie narzędzia"),
           "stopped": tr("Przerwane")}
    first = [
        (tr("Ewaluacja promptu"), "%.2f s" % prompt_s if prompt_s else ""),
        (tr("Szybkość promptu"), "%.1f tok/s" % (prompt_n / prompt_s) if prompt_s and prompt_n else ""),
        (tr("Generowanie"), "%.2f s" % gen_s if gen_s else ""),
        (tr("Szybkość"), "%.1f tok/s" % speed if speed else ""),
        (tr("Tokeny"), thousands(total("tokens"))),
        (tr("Zaakceptowane szkice"), "%s / %s (%d%%)" % (thousands(total("draft_ok")), thousands(drafted),
                                                       100 * total("draft_ok") // drafted) if drafted else ""),
        (tr("Pierwszy token"), "%.2f s" % runs[0]["first_s"] if runs[0].get("first_s") else ""),
        (tr("Trafienia w pamięci podręcznej"), thousands(total("cache_n")) if total("cache_n") else "")]
    last = [
        (tr("Łącznie"), "%.2f s" % total("seconds")),
        (tr("Kontekst"), thousands(runs[-1]["ctx"]) if runs[-1].get("ctx") else ""),
        (tr("Kroki modelu"), str(len(runs)) if len(runs) > 1 else ""),
        (tr("Fragmenty"), thousands(total("chunks")) if total("chunks") else ""),
        (tr("Powód zatrzymania"), why.get(runs[-1].get("finish"), runs[-1].get("finish", "")))]
    return [[(k, v) for k, v in group if v] for group in (first, last)]

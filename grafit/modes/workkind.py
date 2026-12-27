"""Which kind of work a request is about: code, a 3D prop, a UI mockup or a circuit board."""
import re

CODE, PROP, UI, PCB = range(4)

# said outright: wins over everything else; checked from the top
STRONG = (
    (PCB, r"\bpcb\b|netlist|kicad|\bfootprint|obwod\w* drukowan|p[łl]yt\w* drukowan|"
          r"schemat\w* (elektr|ideow|po[łl][ąa]cze)"),
    (PROP, r"\bprop(a|y|ów|s)?\b|model\w* 3d|\b3d\b.*\bmodel|\bblender|\bfbx\b|low[ -]?poly"),
    (UI, r"makiet|mock[ -]?up|uxml|\buss\b|(zaprojektuj|narysuj|design)\w*.{0,40}(ekran|menu|interfejs|\bui\b|\bhud\b|screen)"),
    # "płytka" alone is also a tile or a flat part of a model, so it yields to the words above
    (PCB, r"p[łl]yt(k[aęiy]|ce)\b"),
)
# program code: beats the weak hints below
CODE_WORDS = (r"\bkod\w*|skrypt|funkcj|\bklas[aeyę]\b|\bmetod|\.(cs|py|cpp|js|ts|h|ino)\b|b[łl][ąa]d|wyj[ąa]t|"
              r"napraw|debug|kompil|refaktor|commit|\btest(y|ów)?\b|arduino|sketch|\bfirmware|\bbug\b|\berror\b|script")
WEAK = {
    PCB: r"rezystor|kondensator|tranzystor|mosfet|dzielnik\w* napi|ne555|cd40\d\d|74hc|uln2\d|diod[aęy]? (led|zenera)|"
         r"diod led|przeka[źz]nik|stabilizator\w* (napi|7805|ams)|uk[łl]ad\w* (elektron|zasilan)",
    UI: r"\bui\b|\bhud\b|interfejs\w* (gr|u[żz]yt)|menu (g[łl][óo]wn|gry|pauz)|ekran\w* (startow|logowan|ustawie|pauz)",
    PROP: r"(zr[óo]b|stw[óo]rz|wymodeluj)\w* .{0,30}(skrzyni|beczk|krzes[łl]|st[óo][łl]\b|szaf[aęk]|rega[łl]|lamp[aęy]|drzwi)",
}


# more things one asks to have made, diminutives too; only right after the verb, in the singular,
# so that "zrób rezerwację stolików" stays a task about code
_OBJECT = (r"stolik|stoliczek|st[óo][łl]|biurko|krzes[łl]o|krzese[łl]ko|taboret|fotel|hoker|[łl]aw(k)?[ęa]|kanap[ęa]|sof[ęa]|"
           r"[łl][óo][żz]ko|p[óo][łl]k[ęa]|szaf(k)?[ęa]|komod[ęa]|rega[łl]|skrzynk?[ęa]|skrzyneczk[ęa]|pude[łl]ko|becz(u[łl])?k[ęa]|"
           r"wiadro|kubek|butelk[ęa]|wazon|doniczk[ęa]|lamp(k)?[ęa]|latarni[ęa]|drabin[ęa]|p[łl]ot")
OBJECTS = (r"(zr[óo]b|stw[óo]rz|wymodeluj)\w* (?:[\w-]+,? ){0,2}(?:%s)\b|"
           r"\b(make|create|model) (?:[\w-]+ ){0,3}(chair|stool|barrel|crate|bookshelf|wardrobe|bench)\b" % _OBJECT)

# what the request forbids is not what it asks for: the rest of such a sentence says nothing about the kind
NEGATED = (r"\b(?:nie (?:\w+(?:aj|uj|ij|yj|ej)(?:cie)?|r[óo]b\w*|tw[óo]rz\w*|rusz\w*)|bez (?=\w+(?:ania|enia)\b|trybu\b|blender|prop)|"
           r"(?:do not|don't|never|without)\b)(?:[^.;!?\n]|\.(?=\w))*")
# source files of a program (not .py: a prop script is one too)
SOURCES = r"\w\.(?:cs|cpp|c|h|ino|js|ts|java|rs|go)\b"
MAKE_MODEL = r"(?:zr[óo]b|stw[óo]rz|wymodeluj|wygeneruj|make|create)\w* .{0,30}\b(?:prop|model)"


def detect(text: str, previous: int = CODE) -> int:
    """The kind for this message; a follow-up without any hint stays with the previous one."""
    low = text.lower()
    low = re.sub(r"```.*?```", " ", low, flags=re.S)                     # pasted logs say nothing about the wish
    low = re.sub(NEGATED, " ", low)
    program = bool(re.search(SOURCES, low)) and not (re.search(OBJECTS, low) or re.search(MAKE_MODEL, low))
    for kind, pattern in STRONG:
        if re.search(pattern, low) and not (program and kind in (PROP, UI)):
            # a certain circuit word stays; "płytka" alone in a task about source files does not
            return CODE if program and pattern == STRONG[-1][1] else kind
    if program:
        return CODE
    if re.search(CODE_WORDS, low):
        return CODE
    for kind, pattern in WEAK.items():
        if re.search(pattern, low):
            return kind
    return PROP if re.search(OBJECTS, low) else previous

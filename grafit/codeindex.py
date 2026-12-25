"""A small search index of the project's code, so the model finds the right place without reading
whole files. No extra model and no VRAM: words of identifiers, ranked like a search engine (BM25)."""
import math
import re
from collections import Counter

CODE = {".cs", ".py", ".js", ".ts", ".tsx", ".jsx", ".c", ".h", ".cpp", ".hpp", ".cc", ".java", ".rs", ".go",
        ".gd", ".kt", ".swift", ".php", ".rb", ".lua", ".sh", ".shader", ".hlsl", ".glsl", ".ino", ".qml",
        ".md", ".json", ".yaml", ".yml", ".toml", ".xml", ".uxml", ".uss", ".html", ".css", ".txt"}
CHUNK, STEP, MAX_FILES, MAX_BYTES = 40, 30, 4000, 300_000
WORD = re.compile(r"[^\W\d_]+|\d+")
CAMEL = re.compile(r"[A-ZĄĆĘŁŃÓŚŹŻ]?[a-ząćęłńóśźż]+|[A-ZĄĆĘŁŃÓŚŹŻ]+(?![a-ząćęłńóśźż])|\d+")


def words(text: str) -> list:
    """NetworkPlayer -> networkplayer, network, player."""
    out = []
    for w in WORD.findall(text):
        low = w.lower()
        out.append(low)
        parts = CAMEL.findall(w)
        if len(parts) > 1:
            out += [p.lower() for p in parts]
    return [w for w in out if len(w) > 1]


class CodeIndex:
    def __init__(self):
        self.files = {}          # path -> (mtime, size, [(first line, Counter, length, heading)])

    def update(self, paths):
        """paths: (relative name, Path) pairs the model may read. Only changed files are read again."""
        seen = {}
        for rel, path in paths:
            if len(seen) >= MAX_FILES:
                break
            if path.suffix.lower() not in CODE or path.is_symlink():
                continue
            try:
                st = path.stat()
                if st.st_size > MAX_BYTES:
                    continue
                old = self.files.get(rel)
                if old and old[:2] == (st.st_mtime_ns, st.st_size):
                    seen[rel] = old
                    continue
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            chunks = []
            name = words(rel)
            for start in range(0, max(1, len(lines)), STEP):
                part = lines[start:start + CHUNK]
                bag = Counter(words("\n".join(part)))
                for w in name:
                    bag[w] += 2                        # the file name says a lot
                heading = next((x.strip() for x in part if re.search(r"\b(class|def|func|void|struct|interface|enum)\b", x)),
                               next((x.strip() for x in part if x.strip()), ""))
                chunks.append((start + 1, bag, sum(bag.values()), heading[:100], len(part)))
                if start + CHUNK >= len(lines):
                    break
            seen[rel] = (st.st_mtime_ns, st.st_size, chunks)
        self.files = seen

    def search(self, query: str, count: int = 8) -> list:
        """[(path, first line, last line, heading)], best first, at most two places per file."""
        terms = set(words(query))
        docs = [(rel, c) for rel, (_m, _s, chunks) in self.files.items() for c in chunks]
        if not docs or not terms:
            return []
        average = sum(c[2] for _r, c in docs) / len(docs)
        found = Counter(t for _r, c in docs for t in terms if t in c[1])
        scored = []
        for rel, (first, bag, length, heading, n) in docs:
            score = 0.0
            for t in terms:
                f = bag.get(t, 0)
                if f:
                    rare = math.log(1 + (len(docs) - found[t] + 0.5) / (found[t] + 0.5))
                    score += rare * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * length / average))
            if score:
                scored.append((score, rel, first, first + max(n, 1) - 1, heading))
        scored.sort(key=lambda x: (-x[0], x[1], x[2]))
        out, per = [], Counter()
        for _score, rel, first, last, heading in scored:
            if per[rel] < 2:
                per[rel] += 1
                out.append((rel, first, last, heading))
            if len(out) >= count:
                break
        return out

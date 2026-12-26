"""Notices a model that writes the same passage over and over (small models do, mostly while thinking)."""

WINDOW = 9000          # characters looked at
CHECK_EVERY = 400      # new characters between two looks
REPEATS, SPAN = 8, 1000


def repeating(text: str) -> bool:
    """Does the text end in one passage repeated many times in a row?"""
    tail = text[-WINDOW:]
    if len(tail) < SPAN:
        return False
    probe = tail[-80:]
    at = tail.rfind(probe, 0, len(tail) - 1)
    if at < 0:
        return False
    period = len(tail) - len(probe) - at
    block = tail[-period:]
    if not any(ch.isalpha() for ch in block):            # rules, table lines and padding are allowed
        return False
    count = 1
    while tail.endswith(block * (count + 1)):
        count += 1
    return count >= REPEATS and count * period >= SPAN


class LoopGuard:
    def __init__(self):
        self.text, self.fresh = {}, 0

    def add(self, kind: str, piece: str) -> bool:
        """True when what is being written has gone round in circles."""
        self.text[kind] = (self.text.get(kind, "") + piece)[-WINDOW:]
        self.fresh += len(piece)
        if self.fresh < CHECK_EVERY:
            return False
        self.fresh = 0
        return repeating(self.text[kind])


def penalties(profile: dict) -> dict:
    """Settings for the second try."""
    return {"dry_multiplier": 0.8, "dry_allowed_length": 40,
            "repeat_penalty": max(1.05, profile.get("repeat_penalty", 1.0)),
            "temperature": max(0.6, profile.get("temperature", 0.6))}

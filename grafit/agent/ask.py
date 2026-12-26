"""The model asks you something instead of guessing: a question with a few answers to click."""

SCHEMA = {"type": "function", "function": {
    "name": "ask_user",
    "description": "Ask the user one question when the request is unclear or a choice is theirs to make. "
                   "Do not ask about things you can find in the project.",
    "parameters": {"type": "object", "properties": {
        "question": {"type": "string"},
        "options": {"type": "array", "items": {"type": "string"}, "description": "2 to 4 short answers"}},
        "required": ["question", "options"]}}}
MAX_OPTIONS = 4


def parse(args: dict):
    """(question, options), or None when there is nothing to ask."""
    question = " ".join(str(args.get("question", "")).split())[:300]
    raw = args.get("options")
    options = []
    for item in raw if isinstance(raw, list) else []:
        text = " ".join(str(item).split())[:80]
        if text and text not in options:
            options.append(text)
    return (question, options[:MAX_OPTIONS]) if question and options else None

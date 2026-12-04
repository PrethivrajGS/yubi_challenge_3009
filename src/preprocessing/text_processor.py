import re
import unicodedata

SPEAKERS = {"agent": "agent", "assistant": "agent", "customer": "customer", "caller": "customer"}
OBFUSCATED = re.compile(r"\b(?:o[ ._-]+t[ ._-]+p|p[ ._-]+i[ ._-]+n|p[ ._-]+a[ ._-]+s[ ._-]+s[ ._-]+w[ ._-]+o[ ._-]+r[ ._-]+d)\b")
SECRETS = re.compile(r"\b\d(?:[ .-]?\d){2,}\b|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b")


def normalize(text):
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Cf")
    normalized = OBFUSCATED.sub(lambda match: re.sub(r"[^a-z]", "", match.group()), normalized)
    return " ".join(normalized.split())


def prepare(conversation):
    if not conversation:
        raise ValueError("Transcript is empty")
    turns = []
    for turn in conversation:
        speaker = SPEAKERS.get(turn.speaker.strip().casefold())
        message = normalize(turn.text)
        if not speaker or not message:
            raise ValueError("Transcript contains an invalid speaker or blank message")
        turns.append((speaker, message))
    if not any(speaker == "agent" for speaker, _ in turns):
        raise ValueError("Transcript has no agent turns")
    return turns


def model_text(text):
    return SECRETS.sub(" [masked] ", text)

import re

# Conservative cues for paraphrases. All matches require human review.
PARAPHRASE = re.compile(
    r"\b(?:read|repeat|recite|dictate|say)\b.{0,55}\b(?:digits|numbers?)\b.{0,55}"
    r"\b(?:phone|text|message|sent|screen)\b"
)


def scan(turns, rules):
    return [
        rules.finding("P001", "semantic", index, "Agent turn resembles a credential request.")
        for index, (speaker, text) in enumerate(turns, 1)
        if speaker == "agent" and PARAPHRASE.search(text)
    ]

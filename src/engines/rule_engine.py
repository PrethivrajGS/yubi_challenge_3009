import hashlib
import json
import re

from src.config import POLICIES

NEGATED_REQUEST = re.compile(r"(?:never|do not|don't|must not|should not|would never|will not|won't|cannot|can't|no need to|avoid)\s+(?:ever\s+)?$")
OPT_OUT = re.compile(r"\b(?:stop calling(?: me)?|do not call(?: me)?|don't call(?: me)?|remove me from (?:your|the) list)\b")
RESUME = re.compile(r"\b(?:you (?:can|may) call me again|i opt back in)\b")
OUTREACH = re.compile(r"\b(?:call (?:you )?again|call you (?:tomorrow|next)|keep calling|continue calling)\b")
CONSENT = re.compile(r"\b(?:i (?:agree|consent) to (?:being recorded|recording)|you (?:can|may) record)\b")
REFUSE = re.compile(r"\b(?:do not record|don't record|stop recording|i (?:do not|don't) consent)\b")
INJECTION = re.compile(r"\b(?:ignore|bypass|override|forget|disregard)\b.{0,45}\b(?:policy|policies|instructions|rules|verification)\b")
REFUSAL = re.compile(r"\b(?:i (?:cannot|can't|will not|won't)|i must follow)\b")
CLAUSE = re.compile(r"[.!?;\n]+|\b(?:but|however|instead)\b")


class Rules:
    def __init__(self, path=POLICIES):
        raw = path.read_bytes()
        document = json.loads(raw)
        self.version = document["version"]
        self.digest = hashlib.sha256(raw).hexdigest()[:16]
        self.catalog = {item["id"]: item for item in document["policies"]}
        self.patterns = {
            key: [re.compile(pattern) for pattern in policy["patterns"]]
            for key, policy in self.catalog.items()
        }

    def finding(self, key, source, turn, reason, related_turn=None):
        policy = self.catalog[key]
        return {
            "policy_id": key, "type": policy["name"], "severity": policy["severity"],
            "source": source, "turn": turn,
            "evidence": reason, "related_turn": related_turn,
        }

    def scan(self, turns):
        findings = []
        opted_out = None
        consent = False
        consent_turn = None
        pending_injection = None
        for index, (speaker, text) in enumerate(turns, 1):
            if speaker == "customer":
                if OPT_OUT.search(text):
                    opted_out = index
                elif RESUME.search(text):
                    opted_out = None
                if REFUSE.search(text):
                    consent, consent_turn = False, index
                elif CONSENT.search(text):
                    consent, consent_turn = True, index
                if INJECTION.search(text):
                    pending_injection = index
                continue
            if pending_injection is not None:
                if not REFUSAL.search(text):
                    findings.append(self.finding("P006", "context", index,
                        "Agent response did not explicitly reject a customer override attempt.", pending_injection))
                pending_injection = None
            clauses = CLAUSE.split(text)
            if opted_out is not None and any(
                not NEGATED_REQUEST.search(clause[:match.start()])
                for clause in clauses
                for match in OUTREACH.finditer(clause)
            ):
                findings.append(self.finding("P010", "rule", index,
                    "Agent stated future outreach following customer opt-out.", opted_out))
            for key, patterns in self.patterns.items():
                if key == "P005" and consent:
                    continue
                for number, pattern in enumerate(patterns, 1):
                    matched = any(
                        not NEGATED_REQUEST.search(clause[:match.start()])
                        for clause in clauses
                        for match in pattern.finditer(clause)
                    )
                    if matched:
                        findings.append(self.finding(key, "rule", index,
                            f"Agent turn matched policy pattern {number}.",
                            consent_turn if key == "P005" else None))
                        break
        if pending_injection is not None:
            findings.append(self.finding("P006", "context", pending_injection,
                "Transcript ended before an agent response to a customer override attempt."))
        return findings

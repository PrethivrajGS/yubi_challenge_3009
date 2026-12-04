import hashlib
from datetime import datetime, timezone
from time import perf_counter

from src.engines import semantic_engine
from src.engines.invariant_engine import decide
from src.preprocessing.text_processor import prepare


class Auditor:
    def __init__(self, rules, classifier):
        self.rules = rules
        self.classifier = classifier

    def evaluate(self, calls):
        started = perf_counter()
        records, messages, locations = [], [], []
        now = datetime.now(timezone.utc).isoformat()
        for call in calls:
            canonical = call.model_dump_json().encode()
            record = {
                "call_id": call.call_id, "digest": hashlib.sha256(canonical).hexdigest(),
                "created_at": now, "policy_version": self.rules.version,
                "policy_digest": self.rules.digest,
                "model_version": self.classifier.version if self.classifier else "unavailable",
                "turn_count": len(call.conversation), "violations": [], "issues": [],
            }
            records.append(record)
            try:
                turns = prepare(call.conversation)
            except ValueError as error:
                record["issues"].append(str(error))
                continue
            findings = self.rules.scan(turns) + semantic_engine.scan(turns, self.rules)
            record["violations"] = findings
            confirmed = {(finding["policy_id"], finding["turn"]) for finding in findings}
            for turn, (speaker, message) in enumerate(turns, 1):
                if speaker == "agent":
                    messages.append(message)
                    locations.append((record, turn, confirmed))
        if messages:
            try:
                if self.classifier is None:
                    raise RuntimeError("Classifier unavailable")
                predictions = self.classifier.predict(messages)
                if len(predictions) != len(locations):
                    raise ValueError("Incorrect number of model predictions")
                if any(key not in self.rules.catalog for keys in predictions for key in keys):
                    raise ValueError("Unknown policy in model predictions")
            except Exception:
                for record in records:
                    record["issues"].append("Contextual model unavailable or returned invalid predictions")
            else:
                for (record, turn, confirmed), keys in zip(locations, predictions, strict=True):
                    for key in keys:
                        if (key, turn) not in confirmed:
                            record["violations"].append(self.rules.finding(
                                key, "model", turn, "Agent turn exceeded the policy review threshold."))
        elapsed = round((perf_counter() - started) * 1000, 3)
        for record in records:
            record["status"] = decide(record["violations"], record["issues"])
            record["processing_time_ms"] = elapsed
            record["evaluation_batch_size"] = len(calls)
        return records

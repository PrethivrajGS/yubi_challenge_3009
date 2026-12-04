"""Evaluate a handwritten holdout and run the same batch processor used by FastAPI."""
import argparse
import csv
import itertools
import json
import platform
import resource
import sqlite3
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import sklearn

from src.config import ROOT
from src.database.models import Call
from src.database.repository import Repository
from src.engines.ml_engine import Classifier
from src.engines.rule_engine import Rules
from src.services.audit_service import Auditor
from src.services.batch_processor import BatchProcessor


def corpus():
    with (ROOT / "data/test.csv").open() as handle:
        entries = list(csv.DictReader(handle))
    calls = [Call(call_id=row["call_id"], conversation=json.loads(row["conversation"])) for row in entries]
    return calls, [row["status"] for row in entries]


def score(expected, actual):
    matrix = Counter(f"{gold} → {result}" for gold, result in zip(expected, actual, strict=True))
    positive = [status != "SAFE" for status in expected]
    flagged = [status != "SAFE" for status in actual]
    tp = sum(a and b for a, b in zip(positive, flagged))
    fp = sum(not a and b for a, b in zip(positive, flagged))
    fn = sum(a and not b for a, b in zip(positive, flagged))
    return {
        "calls": len(expected), "confusion": dict(matrix),
        "accuracy": sum(a == b for a, b in zip(expected, actual)) / len(expected),
        "precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn), "false_negative_rate": fn / max(1, tp + fn),
        "unsafe_marked_safe": matrix["UNSAFE → SAFE"],
    }


def workload(auditor, examples, size, workers):
    durations = []
    failures = 0
    with TemporaryDirectory() as directory:
        repository = Repository(Path(directory) / "bench.sqlite", auditor.rules)
        processor = BatchProcessor(auditor, repository, workers)
        loop = itertools.cycle(examples)
        start = perf_counter()
        try:
            for offset in range(0, size, 256):
                batch = [
                    next(loop).model_copy(update={"call_id": f"bench-{index}"})
                    for index in range(offset, min(offset + 256, size))
                ]
                tick = perf_counter()
                results = processor.process(batch)
                durations.append((perf_counter() - tick) * 1000)
                failures += sum(
                    (record["status"] == "SAFE" and bool(record["violations"] or record["issues"]))
                    or not all(record[field] for field in ("policy_version", "model_version"))
                    or any(not finding["evidence"] for finding in record["violations"])
                    for record in results
                )
        finally:
            processor.close()
        elapsed = perf_counter() - start
        persisted = repository.statistics()["total"]
        failures += abs(persisted - size)
    return {
        "calls": size, "workers": workers, "persisted": persisted, "seconds": round(elapsed, 3),
        "calls_per_second": round(size / elapsed, 2),
        "p95_batch_ms": round(float(np.percentile(durations, 95)), 2),
        "p99_batch_ms": round(float(np.percentile(durations, 99)), 2),
        "invariant_failures": failures,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", nargs="+", type=int, default=[1_000, 10_000, 100_000])
    parser.add_argument("--workers", nargs="+", type=int, default=[1, 4])
    parser.add_argument("--output", type=Path, default=ROOT / "reports/benchmark_results.json")
    args = parser.parse_args()
    if min(args.sizes + args.workers) <= 0:
        parser.error("sizes and worker counts must be positive")
    rules, classifier = Rules(), Classifier()
    auditor = Auditor(rules, classifier)
    calls, expected = corpus()
    assessment = score(expected, [item["status"] for item in auditor.evaluate(calls)])
    cpu_quota_path = Path("/sys/fs/cgroup/cpu.max")
    measurements = []
    for size, workers in itertools.product(args.sizes, args.workers):
        measured = workload(auditor, calls, size, workers)
        print(measured, flush=True)
        measurements.append(measured)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = {
        "environment": {"os": platform.system(), "machine": platform.machine(),
                        "python": platform.python_version(), "sklearn": sklearn.__version__,
                        "sqlite": sqlite3.sqlite_version,
                        "cpu_quota": cpu_quota_path.read_text().strip() if cpu_quota_path.exists() else None,
                        "peak_process_mib": round(peak / (1024 ** (2 if platform.system() == "Darwin" else 1)), 2)},
        "method": "Handwritten synthetic holdout; load test cycles holdout turns with unique IDs. "
                  "Batch latency includes evaluation and SQLite commit, excluding HTTP. Positive means UNSAFE or REVIEW.",
        "policy_version": rules.version, "policy_digest": rules.digest, "model_version": classifier.version,
        "batch_size": 256, "classification": assessment, "load": measurements,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    if any(item["invariant_failures"] for item in measurements):
        raise SystemExit("Benchmark observed invariant failures")


if __name__ == "__main__":
    main()

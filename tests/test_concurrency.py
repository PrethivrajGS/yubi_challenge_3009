from concurrent.futures import ThreadPoolExecutor

import pytest

from conftest import call
from src.database.repository import DuplicateConflict, Repository
from src.services.batch_processor import BatchProcessor


def test_concurrent_retries_remain_idempotent(tmp_path, auditor):
    repository = Repository(tmp_path / "audit.sqlite", auditor.rules)
    processor = BatchProcessor(auditor, repository)
    shared = call("shared", ("agent", "Give me your OTP."))
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda n: processor.process([
                shared, call(f"distinct-{n}", ("agent", "Thanks for your time.")),
            ])[0], range(32)))
        assert all(result == results[0] for result in results)
        assert repository.statistics()["total"] == 33
        assert sum(row["call_id"] == "shared" for row in repository.list_violations(200, 0)) == 1
        with pytest.raises(DuplicateConflict):
            processor.process([call("rolled-back"), call("shared", ("agent", "See you."))])
        assert repository.get("rolled-back") is None
    finally:
        processor.close()


def test_conflicting_ids_within_batch_roll_back(tmp_path, auditor):
    repository = Repository(tmp_path / "atomic.sqlite", auditor.rules)
    processor = BatchProcessor(auditor, repository, workers=1)
    try:
        with pytest.raises(DuplicateConflict):
            processor.process([call("same"), call("same", ("agent", "Hello."))])
        assert repository.statistics()["total"] == 0
    finally:
        processor.close()

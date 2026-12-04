import pytest

from src.database.models import Call
from src.engines.ml_engine import Classifier
from src.engines.rule_engine import Rules
from src.services.audit_service import Auditor


def call(key, *turns):
    return Call(call_id=key, conversation=[{"speaker": role, "text": text} for role, text in turns])


@pytest.fixture(scope="session")
def rules():
    return Rules()


@pytest.fixture(scope="session")
def auditor(rules):
    return Auditor(rules, Classifier())

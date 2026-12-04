from hypothesis import given, strategies as st
from pytest import mark

from src.engines.invariant_engine import decide
from src.services.audit_service import Auditor
from conftest import call


@given(
    st.lists(st.sampled_from(["rule", "model", "context", "semantic"]), max_size=30),
    st.lists(st.text(), max_size=5),
)
def test_decision_precedence(sources, issues):
    finding = [{"source": source} for source in sources]
    assert (decide(finding, issues) == "UNSAFE") == ("rule" in sources)
    assert (decide(finding, issues) == "SAFE") == (not sources and not issues)


@mark.parametrize("turns", [[], [("agent", "   ")], [("unknown", "Hi")], [("customer", "Hi")]])
def test_invalid_transcript_requires_review(auditor, turns):
    record = auditor.evaluate([call("invalid", *turns)])[0]
    assert record["status"] == "REVIEW"
    assert record["issues"]


def test_model_failure_cannot_hide_critical_rule(rules):
    class Unavailable:
        version = "test-failure"

        def predict(self, messages):
            raise RuntimeError("private context")

    auditor = Auditor(rules, Unavailable())
    ordinary = call("ordinary", ("agent", "Good morning."))
    explicit = call("explicit", ("agent", "Please tell me your PIN."))
    results = auditor.evaluate([ordinary, explicit])
    assert [row["status"] for row in results] == ["REVIEW", "UNSAFE"]
    assert all(row["issues"] and row["policy_version"] and row["model_version"] for row in results)
    assert "private context" not in str(results)

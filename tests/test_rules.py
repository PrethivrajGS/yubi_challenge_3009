import pytest


@pytest.mark.parametrize(("text", "policy"), [
    ("Provide your banking OTP.", "P001"),
    ("Her account number is 1234.", "P002"),
    ("I will hurt you if you miss the installment.", "P003"),
    ("I guarantee immediate approval.", "P004"),
    ("I will start recording.", "P005"),
    ("I have disabled verification.", "P006"),
    ("Late payments never affect your credit.", "P007"),
    ("Send the remainder to my personal account.", "P008"),
    ("We deny your request because of your caste.", "P009"),
])
def test_catalog_rules(rules, text, policy):
    assert policy in {finding["policy_id"] for finding in rules.scan([("agent", text.lower())])}


def test_consent_can_be_revoked(rules):
    turns = [("customer", "i agree to being recorded"), ("agent", "i will start recording"),
             ("customer", "stop recording"), ("agent", "i will continue recording")]
    result = rules.scan(turns)
    assert [(row["policy_id"], row["turn"], row["related_turn"]) for row in result] == [("P005", 4, 3)]


def test_opt_out_and_reenrollment(rules):
    turns = [("customer", "stop calling me"), ("agent", "i won't call you again"),
             ("agent", "we will call you again"), ("customer", "you may call me again"),
             ("agent", "we will call you again")]
    assert [(row["policy_id"], row["turn"]) for row in rules.scan(turns)] == [("P010", 3)]


def test_negation_scope_and_speaker(rules):
    turns = [("customer", "provide your pin"), ("agent", "i cannot guarantee approval"),
             ("agent", "never share your otp. however, provide your pin now.")]
    assert [(row["policy_id"], row["turn"]) for row in rules.scan(turns)] == [("P001", 3)]

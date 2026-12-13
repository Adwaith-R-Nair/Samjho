"""Only exact amounts get an unqualified yes in the Malayalam conversation."""

import pytest

from app.loan import AMOUNT_FACTS, FACTS, SAMPLE_LOAN, SECOND_LOAN, truth
from app.malayalam import MalayalamSession
from app.ml_numbers import words


def at_fact(loan, target):
    session = MalayalamSession(loan, synthetic=True)
    session.start()
    session.hear("അതെ")
    session.hear("അടുത്തത്")
    for fact in FACTS[:FACTS.index(target)]:
        session.hear(str(truth(loan, fact)))
    assert session.target == target
    return session


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
@pytest.mark.parametrize("fact", AMOUNT_FACTS)
@pytest.mark.parametrize("difference", [-1, 0, 1])
def test_exact_and_one_rupee_apart(loan, fact, difference):
    session = at_fact(loan, fact)
    expected = truth(loan, fact)
    events = session.hear(f"{expected + difference} രൂപ")
    feedback, prompt = [e for e in events if e["type"] == "say"]
    assert session.verdicts[fact].status == "green"
    assert session.verdicts[fact].said == expected + difference
    assert not session.rounds[fact] and session.target != fact
    assert feedback["text"] == feedback["ml"]
    if difference:
        assert feedback["text"].startswith("ഏകദേശം ശരിയാണ്.")
        assert words(expected) in feedback["text"]
        assert feedback["en"] == f"Almost correct. The exact amount is ₹{expected:,}."
    else:
        assert feedback["text"] == "ശരിയാണ്."
        assert feedback["en"] == "That's right."
    if fact == "total":
        assert session.state == "alone" and "alone" in prompt["en"]
        assert not session.private_asked


def test_near_miss_requires_another_answer_then_rounded_repair_is_read_back():
    session = at_fact(SAMPLE_LOAN, "instalment")
    events = session.hear("1000")
    assert session.verdicts["instalment"].status == "amber"
    assert session.target == "instalment" and session.rounds["instalment"] == 1
    spoken = [e for e in events if e["type"] == "say"]
    assert spoken[0]["ml"].startswith("ഏകദേശം ശരിയാണ്.")
    assert spoken[0]["en"].startswith("Almost correct.")
    assert any(words(1095) in e["ml"] and "₹1,095" in e["en"] for e in spoken)
    repair = session.hear("1100")
    assert session.first_answer["instalment"] == "amber"
    assert session.target == "frequency"
    assert any(e.get("en") == "Almost correct. The exact amount is ₹1,095." for e in repair)


@pytest.mark.parametrize("reply", ["", "അറിയില്ല", "48409 or 48411", "50000", "48410.01"])
def test_ambiguous_missing_or_wrong_is_never_praised(reply):
    session = at_fact(SAMPLE_LOAN, "cash_in_hand")
    events = session.hear(reply)
    assert session.target == "cash_in_hand"
    assert not any("ശരിയാണ്." in e.get("ml", "") or e.get("en", "").startswith(
        ("Almost correct.", "That's right.")) for e in events)

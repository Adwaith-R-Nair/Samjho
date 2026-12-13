"""A request for a specific amount must survive the private check and later choice."""

import pytest

from app import receipts, records
from app.flow import Session
from app.loan import SECOND_LOAN
from app.record import verify_record


def at_private(lang="en"):
    session = Session(synthetic=True, lang=lang, loan=SECOND_LOAN)
    session.start()
    for reply in ("yes", "I get 29000 in hand, 1000 deducted, 685 every week, total 34250", "yes"):
        session.hear(reply)
    assert session.state == "private"
    return session


@pytest.mark.parametrize("lang,report", [
    ("en", "The agent asked for five hundred rupees."),
    ("en", "They asked for five hundred rupees extra."),
    ("en", "The agent demanded 500 from me."),
    ("en", "The officer requested ₹ 500."),
    ("en", "The agent wants 500."),
    ("en", "The officer wants five hundred rupees."),
    ("en", "The agent is asking for another ₹500."),
    ("en", "He asked for another 500."),
    ("en", "They are demanding 500 from us."),
    ("en", "She asked for my name he demanded 500."),
    ("en", "The agent asked for INR 500."),
    ("en", "The collector wanted five hundred."),
    ("en", "The agent charged five hundred rupees from me."),
    ("en", "I asked for 30000 and he demanded 500 from me."),
    ("en", "No one asked me for money, the agent demanded 500."),
    ("en", "Nobody asked for 500, the agent took 600 in cash."),
    ("en", "They never asked for money and the agent demanded 500 rupees."),
    ("en", "The agent asked for 500, I already paid the processing fee."),
    ("en", "No one asked me for money the agent demanded 500."),
    ("en", "The agent didn't ask for cash he took 500."),
    ("en", "I asked why he wanted 500 from me."),
    ("en", "Nobody asked for money except the officer who asked for 500."),
    ("en", "I asked about fees and the agent demanded 500."),
    ("en", "The agent never asked for 500 and threatened me."),
    ("en", "They took five hundred rupees even though I paid the fee."),
    ("en", "They demanded 500 on top of the processing fee."),
    ("en", "The agent asked for five hundred rupees if I wanted this loan."),
    ("en", "No one asked for money, but the officer demanded five hundred rupees."),
    ("hi", "Agent ne paanch sau rupaye maange."),
    ("hi", "एजेंट ने पाँच सौ रुपये माँगे।"),
    ("hi", "Kisi ne nahi maanga par agent ne 500 maange."),
    ("hi", "किसी ने नहीं मांगा था पर अधिकारी ने 500 रुपये मांगे।"),
])
@pytest.mark.parametrize("choice,decision", [("yes", "not_given"), ("no", "declined")])
def test_amount_report_in_private_stays_protected(lang, report, choice, decision):
    session = at_private(lang)
    session.hear(report)
    assert session.state == "final_consent" and session.extra_money_reported is True
    ending = next(event for event in session.hear(choice) if event["type"] == "record")
    record = ending["record"]
    assert verify_record(record) and record["consent"] == decision
    assert record["right_after_samjho"] == 5
    assert ending["receipt"]["document"]["review_needed"] is True
    assert receipts.verify(ending["receipt"], receipts.public_key(), record)
    records.add(record, label="SYNTHETIC")
    row = records.overview(None)["rows"][0]
    assert row["flags"].count("HOLD_REVIEW") == 1
    assert row["handoff"]["step"] == "protect" and not row["handoff"]["contact"]
    assert report not in str(row) and report not in str(ending["receipt"])


def test_private_amount_then_no_then_yes_cannot_clear_the_case():
    session = at_private()
    for text in ("The agent asked for five hundred rupees.", "no", "yes"):
        session.hear(text)
    assert session.done and session.consent == "declined"
    assert session.extra_money_reported and records.needs_review(session.record())


def test_private_amount_alongside_refusal_keeps_both_outcomes():
    session = at_private()
    session.hear("I do not want this loan. The agent demanded 500 from me.")
    assert session.done and session.consent == "declined"
    assert session.extra_money_reported


@pytest.mark.parametrize("reply", [
    "Five hundred rupees",
    "Was it five hundred or six hundred rupees?",
    "What if the agent asked for five hundred rupees?",
    "If the agent demanded 500 from me, what should I do?",
    "Nobody asked me for ₹500.",
    "The officer never asked me for five hundred rupees.",
    "The officer did not demand 500 from me.",
    "The agent asked for 685 every week.",
    "The agent asked for six hundred rupees as the processing fee.",
    "They charged 400 for insurance.",
    "The officer asked for 685 rupees as an instalment.",
    "They asked for 500 copies.",
    "They asked for two things.",
    "The officer asked me for one more document.",
    "If the officer wants five hundred rupees what do I do?",
    "They are asking for 685 every week.",
    "The agent wants 400 for the insurance.",
    "He wants two more photos.",
    "They asked for three weeks.",
    "The agent asked me for my address.",
    "No one asked me for extra ₹500.",
    "The agent did not ask me for an extra 500.",
    "They asked for 500, just the processing fee.",
    "They asked for two witnesses.",
    "They asked me for one signature.",
    "The officer wanted four photos.",
    "Nobody said the officer demanded 500.",
    "It is not true that the officer demanded 500.",
    "The collector asked me for 2 ID cards.",
    "He took 30 minutes.",
    "I asked for 30000.",
    "Agar agent paanch sau maange to kya karu?",
    "Agent ne paanch sau rupaye nahi maange.",
    "अगर एजेंट ने 500 रुपये माँगे तो क्या करें?",
    "एजेंट ने पाँच सौ रुपये नहीं माँगे।",
])
def test_amount_alone_or_routine_terms_do_not_establish_a_demand(reply):
    session = at_private()
    session.hear(reply)
    assert session.extra_money_reported is not True
    assert not any(e.get("case") == "HOLD_REVIEW" for e in session.ledger.entries)


@pytest.mark.parametrize("reply", [
    "They threatened me when I asked about the 500 fee.",
    "He asked for 685 every week then threatened me.",
    "I asked for 30000 then he threatened me.",
    "The agent threatened to beat me if I asked him about 500.",
])
def test_threat_survives_a_routine_or_hypothetical_payment(reply):
    session = at_private()
    session.hear(reply)
    assert session.extra_money_reported is True

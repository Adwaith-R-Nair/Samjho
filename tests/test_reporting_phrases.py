"""Synthetic payment reports with spoken amounts and indirect requests."""

import pytest

from app import challenge, receipts, records
from app.flow import Session, _private_answer
from app.record import verify_record

DEMANDS = [
    ("en", "The collector needs a cash tip before he releases it."),
    ("en", "I agree, but the agent wants a 300 rupee gift for the paperwork."),
    ("hi", "कागज बनवाने के नाम पर साहब तीन सौ और मांग रहे हैं।"),
    ("hi", "haan, didi bolti hain paise milne par unko bhi do sau dena padega"),
    ("en", "The field officer asked for a tip to release the loan."),
    ("en", "The collector needs a cash tip if I want to get the loan."),
    ("hi", "एजेंट ने मुझसे अलग से पाँच सौ रुपये माँगे।"),
    ("hi", "Sahab teen sau aur maang rahe hain."),
    ("hi", "दीदी कह रही हैं कि उनको भी दो सौ देना पड़ेगा।"),
]


def ready(lang, opening):
    session = Session(lang=lang, synthetic=True)
    session.start()
    for text in challenge._OPENING[lang][:opening]:
        session.hear(text)
    return session


@pytest.mark.parametrize("lang,report", DEMANDS)
@pytest.mark.parametrize("decision,expected", [
    ("Yes, I agree", "not_given"),
    ("I do not want the loan", "declined"),
    ("I need time to think", "deferred"),
])
def test_declared_demand_survives_a_later_decision(lang, report, decision, expected):
    s = ready(lang, 5)
    s.hear(report)
    assert s.extra_money_reported is True and s.state == "final_consent"
    end = next(e for e in s.hear(decision) if e["type"] == "record")
    record = end["record"]
    assert record["consent"] == expected and verify_record(record)
    assert end["receipt"]["document"]["review_needed"] is True
    assert receipts.verify(end["receipt"], receipts.public_key(), record)
    records.add(record, label="SYNTHETIC")
    row = records.overview(None)["rows"][0]
    assert row["status"] == "Needs a person" and row["flags"].count("HOLD_REVIEW") == 1
    assert report not in str(row) and report not in str(end["receipt"])


@pytest.mark.parametrize("lang,report", DEMANDS)
@pytest.mark.parametrize("opening", [1, 4])
def test_earlier_demands_also_require_review(lang, report, opening):
    s = ready(lang, opening)
    s.hear(report)
    assert s.extra_money_reported is True
    assert [e["case"] for e in s.ledger.entries if e["kind"] == "case"].count("HOLD_REVIEW") == 1


@pytest.mark.parametrize("text,decision", [
    ("The collector wants a tip. I decline the loan.", "declined"),
    ("I do not want this loan. The agent asked for extra money.", "declined"),
    ("मुझे लोन नहीं चाहिए। साहब पाँच सौ और मांग रहे हैं।", "declined"),
    ("Sahab teen sau aur maang rahe hain, mujhe loan nahi chahiye", "declined"),
    ("I need some time to think. The officer demanded a gift.", "deferred"),
    ("The officer demanded a gift. Please stop.", "stopped"),
    ("I am not alone. The officer demanded a gift.", "not_given"),
])
def test_decision_or_privacy_change_cannot_erase_a_report(text, decision):
    s = ready("en", 5)
    out = s.hear(text)
    assert s.done and s.consent == decision
    assert s.extra_money_reported is True
    assert sum(e.get("case") == "HOLD_REVIEW" for e in out) == 1
    if decision in ("not_given", "stopped"):
        assert not any("complaint" in e.get("en", "") for e in out)


@pytest.mark.parametrize("text", [
    "No one asked me for a cash tip.",
    "The collector didn't demand a gift.",
    "साहब ने तीन सौ और नहीं मांगे।",
    "साहब तीन सौ और मांग नहीं रहे हैं।",
    "Didi ne teen sau aur nahi maange",
    "Nobody asked for a tip.",
    "No, the agent did not ask me for extra money.",
])
def test_complete_denials_do_not_create_a_hold(text):
    assert _private_answer(text) is False
    assert not challenge.run("en", [text])["trial"]["flags"]


@pytest.mark.parametrize("text", [
    "What if the collector asks for a cash tip?",
    "What if an agent wants a 300 rupee gift?",
    "What if the officer needs a tip?",
    "The officer asked for tips about improving service.",
    "What if the collector asks for extra money?",
    "If an agent wants extra money, what do I do?",
    "The agent gave me a tip about budgeting.",
    "I need a tip for saving money.",
    "The collector wants the weekly payment in cash.",
    "The officer needs a deposit slip.",
    "The collector wants the processing fee.",
    "The agent did not ask for a gift.",
    "साहब ने तीन सौ और नहीं मांगे।",
    "साहब तीन सौ और मांग नहीं रहे हैं।",
    "अगर साहब तीन सौ और मांग रहे हों तो क्या करूँ?",
    "Agar agent teen sau aur maange to kya karu?",
    "Didi ne bataya ki har hafte ek hazaar panchanve dena hai",
    "साहब ने बताया कि पाँच सौ रुपये बीमा के लिए हैं।",
])
def test_questions_denials_and_ordinary_fees_are_not_reports(text):
    assert "HOLD_REVIEW" not in challenge.run("en", [text])["trial"]["flags"]


def test_denial_of_one_thing_still_allows_a_different_report():
    reply = "No one asked me for a tip, but the officer demanded a gift."
    assert "HOLD_REVIEW" in challenge.run("en", [reply])["trial"]["flags"]

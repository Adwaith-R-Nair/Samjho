"""Synthetic checks of the private question through the same turns as a call."""

import pytest

from app import lines, records
from app.flow import Session
from app.record import verify_record


@pytest.fixture
def private():
    session = Session(lang="en", synthetic=True)
    session.start()
    for text in ("yes", "next", "48410 cash in hand, 1590 deducted, 1095 weekly, 56940 total", "yes"):
        session.hear(text)
    assert session.state == "private"
    return session


def finish(session, expected="not_given"):
    assert session.state == "final_consent"
    record = session.hear("yes")[-1]["record"]
    assert verify_record(record) and record["consent"] == expected
    records.add(record, label="SYNTHETIC")
    return records.overview(None)["rows"][0]


@pytest.mark.parametrize("text", [
    "No, but he threatened me.",
    "No, I was threatened",
    "No, but he promised a gift",
    "I was promised a free gift",
    "Yes, someone asked me",
    "No, I was asked to pay extra",
    "He took money from me",
    "No, but he made me pay five hundred",
    "No, but I had to give him five hundred",
    "Nobody asked for money but he threatened me.",
    "No one asked for extra money. They promised a gift.",
    "नहीं, पर उन्होंने धमकी दी",
    "नहीं, लेकिन उसने मुझे धमकाया",
    "किसी ने पैसे नहीं माँगे पर उन्होंने एक तोहफ़े का वादा किया",
    "nahi lekin usne dhamki di",
    "kisi ne paise nahi maange, par usne dhamkaya",
])
def test_a_denial_does_not_erase_a_report(private, text):
    private.hear(text)
    assert private.extra_money_reported is True
    row = finish(private)
    assert row["flags"] == ["HOLD_REVIEW"] and row["status"] == "Needs a person"


@pytest.mark.parametrize("text", [
    "No one asked for extra money.",
    "Nobody asked me for a bribe",
    "No, they didn't ask me for extra money.",
    "No one asked me to pay extra",
    "I was not asked for a bribe",
    "No, the agent did not ask me for extra money",
    "No, nobody promised anything different.",
    "No, no extra money",
    "No one threatened me",
    "I wasn't threatened",
    "No, nobody took anything",
    "किसी ने कोई रिश्वत नहीं मांगी",
    "नहीं, किसी ने मुझसे अलग से पैसे नहीं माँगे।",
    "किसी ने मुझे धमकी नहीं दी",
    "मुझसे किसी ने अलग से पैसे नहीं मांगे",
    "kisi ne mujhse extra paise nahi maange",
    "nahi, kisi ne rishwat nahi maangi",
    "kisi ne dhamki nahi di",
])
def test_a_complete_denial_does_not_create_a_report(private, text):
    private.hear(text)
    assert private.extra_money_reported is False
    row = finish(private, "given")
    assert not row["flags"] and row["status"] == "Clear"


@pytest.mark.parametrize("text", [
    "I am not alone anymore",
    "My husband is listening. Say that again",
    "Yes, the agent is now beside me",
    "No, someone can hear me",
    "I'm on speakerphone",
    "नहीं, मैं अब अकेली नहीं हूँ",
    "अभी पति पास में बैठे हैं",
    "ab main akeli nahi hoon",
    "agent sun raha hai",
    "The agent told me to say no",
    "He asked me to say no",
    "My husband just walked in",
])
def test_lost_privacy_cannot_become_a_clean_no_or_a_repeat(private, text):
    events = private.hear(text)
    assert private.extra_money_reported is None and not private.private_asked
    assert any(e["kind"] == "private_interrupted" for e in private.ledger.entries)
    assert not any(e.get("en") == lines.private_check()["en"] for e in events)
    row = finish(private)
    assert row["flags"] == ["CALLBACK"] and row["status"] == "Needs a person"


def test_lost_privacy_and_a_report_together_need_silent_review(private):
    events = private.hear("The agent is listening. He threatened me.")
    assert private.extra_money_reported is True
    assert not any("threat" in e.get("en", "") for e in events)
    assert set(finish(private)["flags"]) == {"CALLBACK", "HOLD_REVIEW"}


def test_a_report_survives_a_stop_request_in_the_same_reply(private):
    events = private.hear("Please stop. He threatened me.")
    assert private.done and private.consent == "stopped"
    assert private.extra_money_reported is True
    assert [e.get("case") for e in events].count("HOLD_REVIEW") == 1
    assert verify_record(private.record())


@pytest.mark.parametrize("text", ["No, I'm not sure", "pata nahi", "मुझे नहीं पता", "Not sure what to say"])
def test_unknown_is_not_a_denial(private, text):
    for _ in range(3):
        private.hear(text)
    assert private.extra_money_reported is None
    assert finish(private)["flags"] == ["CALLBACK"]


def test_question_about_the_prompt_is_not_a_report(private):
    events = private.hear("What do you mean by extra money?")
    assert private.state == "private" and private.extra_money_reported is None
    assert any(e.get("en") == lines.private_explain()["en"] for e in events)


def test_later_denial_cannot_erase_an_earlier_hold():
    session = Session(lang="en", synthetic=True)
    session.start()
    for text in ("yes", "The agent took a bribe", "next",
                 "48410 cash in hand, 1590 deducted, 1095 weekly, 56940 total", "yes",
                 "Nobody asked for extra money"):
        session.hear(text)
    assert session.extra_money_reported is True
    assert finish(session)["flags"] == ["HOLD_REVIEW"]


@pytest.mark.parametrize("text", [
    "No one asked for extra money", "Nobody demanded a bribe", "किसी ने मुझे धमकी नहीं दी",
])
def test_explicit_denial_before_the_private_question_does_not_trigger_a_hold(text):
    session = Session(synthetic=True)
    session.start()
    session.hear("yes")
    events = session.hear(text)
    assert session.extra_money_reported is None
    assert not any(event.get("case") == "HOLD_REVIEW" for event in events)

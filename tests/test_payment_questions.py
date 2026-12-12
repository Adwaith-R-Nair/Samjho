"""A yes cannot settle a cost or a rescheduling question absent from the statement."""
import pytest

from app import challenge, guide, records
from app.payment import unpriced_question
from app.flow import Session
from app.record import verify_record

UNKNOWN = (
    "How much is the fine for a missed payment?",
    "What if I'm charged a fine for a missed payment?",
    "If I miss a week, do I pay two instalments next week?",
    "If I miss a week, when must I make up the payment?",
    "Will I owe two payments if I missed one",
    "Is there a fine",
    "How much is the fine",
    "When do I catch up on a missed instalment",
    "How long is the grace period?", "Can I skip a week?",
    "How many days late can I pay?",
    "Kitna jurmana lagega agar kisht chhoot jaye",
    "Ek kist reh gayi to agli baar do kist deni hongi kya",
    "Kisht late hui to fine lagega",
    "एक किस्त छूट गई तो क्या अगले हफ्ते दो किस्तें देनी होंगी",
    "जुर्माना कितना है",
    "किश्त छूट जाए तो कब भरनी होगी",
    "देरी पर अतिरिक्त शुल्क कितना होगा",
)


@pytest.mark.parametrize("phrase", UNKNOWN)
@pytest.mark.parametrize("reply,decision", [("I agree", "not_given"), ("No", "declined"), ("later", "deferred")])
def test_unpriced_turn_cannot_disappear_after_choice(phrase, reply, decision):
    s = Session(lang="en", synthetic=True)
    s.start()
    for text in challenge._OPENING["en"]:
        s.hear(text)
    out = s.hear(phrase)
    assert s.state == "final_consent" and s.questions == [phrase]
    assert any("not specified" in e.get("en", "") for e in out)
    s.hear(phrase)
    assert s.questions == [phrase]
    s.hear(reply)
    assert s.done and s.consent == decision and verify_record(s.record())
    records.add(s.record(), label="SYNTHETIC")
    row = records.overview(None)["rows"][0]
    assert row["pending"] == 1 and row["status"] == "Needs a person"


@pytest.mark.parametrize("phrase", UNKNOWN)
def test_guide_lacks_a_late_price_or_catchup_schedule(phrase):
    assert guide.intent(phrase) in {"late", "unknown"}


@pytest.mark.parametrize("phrase", [
    "I am fine", "I'm fine with this amount", "I agree, that is fine.",
    "Is paying weekly fine?", "The fee is fine with me", "Processing fee kitni hai?",
    "How much are the weekly instalments?", "How much would two instalments be?",
    "How much do I get after the fee?", "Do I pay every week?", "I missed the last word",
    "Could you repeat the fee? I missed what you said.", "har hafte do kist", "I will decide later",
])
def test_payment_controls(phrase):
    assert not unpriced_question(phrase)


@pytest.mark.parametrize("phrase", [
    "How much is the processing fee?", "How much will I pay each week?", "फीस कितनी है?",
])
def test_known_amounts_still_allow_an_informed_choice(phrase):
    result = challenge.run("en", [phrase, "I agree"])["trial"]
    assert result["consent"] == "given" and not result["pending"]


def test_payment_intent_does_not_preempt_a_report_or_secret_warning():
    assert guide.intent("My agent demands a late fine") == "safety"
    assert guide.intent("Can I use my PIN to pay a late fine?") == "private"

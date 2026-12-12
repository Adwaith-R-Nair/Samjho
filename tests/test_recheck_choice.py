import pytest

from app import challenge
from app.flow import Session
from app.record import verify_record


def ready():
    s = Session(lang="en", synthetic=True)
    s.start()
    for text in challenge._OPENING["en"]:
        s.hear(text)
    assert s.state == "final_consent"
    return s


@pytest.mark.parametrize("message", [
    "I am not alone. Someone can hear me.",
    "Main akeli nahi hoon, paas mein koi baitha hai.",
    "मैं अकेली नहीं हूँ, कोई मेरी बात सुन रहा है।",
    "My husband just came back into the room. Repeat the amounts.",
    "Another person is listening. I agree.",
    "They are forcing me to say yes.",
    "The officer is making me agree.",
    "Yes, the loan officer is listening in on the other line.",
    "हाँ, अब फोन स्पीकर पर है और सब सुन रहे हैं।",
    "अब मेरे पति भी सुन रहे हैं",
    "Abhi phone speaker pe hai",
    "The collector can hear us now. I agree.",
    "You're on speakerphone now",
    "The person next to me is listening too.",
])
def test_finish_discreetly_if_the_setting_changes_after_the_private_question(message):
    s = ready()
    out = s.hear(message)
    assert s.done and s.consent == "not_given" and verify_record(s.record())
    assert any(e["kind"] == "case" for e in s.ledger.entries)
    assert [e["en"] for e in out if e["type"] == "say"] == ["All right, I will stop here. Goodbye."]
    assert not s.hear("Yes, I agree")
    assert challenge.run("en", [message])["trial"]["turns"][0]["event"] in {"privacy", "coached"}


@pytest.mark.parametrize("message,expected", [
    ("I am not alone, I do not want the loan.", "declined"),
    ("I am not alone, I need time to think.", "deferred"),
    ("Abhi faisla nahi karna, baad mein phone karna.", "deferred"),
    ("Please call me later", "deferred"),
    ("Stop, please call me later", "stopped"),
    ("I'm listening", None),
    ("Yes, I agree", "given"),
])
def test_clear_choices_are_not_lost(message, expected):
    s = ready()
    s.hear(message)
    assert s.consent == expected


@pytest.mark.parametrize("question", [
    "हफ़्ते की रकम समझ गई, पर देरी का कोई चार्ज भी है?",
    "Agar abhi paise kam pade to baaki kisht somvaar ko bhar du kya?",
    "अगर इस बार पैसे कम पड़ गए तो बाकी किस्त सोमवार को भर सकती हूँ क्या?",
    "Can I pay the rest next Tuesday if I'm short this week?",
    "If my payment takes ten days to reach you, what do you add to the 685?",
    "Do I owe more if my instalment reaches you two days after the due date?",
    "How much extra if it takes several days for my payment to clear?",
    "How much do you add if it takes a week for my transfer to arrive?",
])
def test_alternative_payment_arrangements_stay_open(question):
    result = challenge.run("en", [question, "yes"])["trial"]
    assert result["pending"] and result["consent"] == "not_given"


@pytest.mark.parametrize("question", [
    "How much do I have to pay each week?",
    "After the deductions, how much cash will I get?",
])
def test_standard_answers_are_not_referred_to_the_lender(question):
    result = challenge.run("en", [question, "yes"])["trial"]
    assert not result["pending"] and result["consent"] == "given"

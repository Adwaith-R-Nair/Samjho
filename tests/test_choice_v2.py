"""Synthetic final replies. Every case reaches the decision through the five checks."""

import pytest

from app.flow import Session
from app.record import verify_record


@pytest.fixture
def ready():
    s = Session(synthetic=True)
    s.start()
    for reply in ("yes", "next", "48410 in hand, 1590 fee, 1095 every week, 56940 total", "yes", "no"):
        s.hear(reply)
    assert s.state == "final_consent" and s.summary()["understood_all"]
    return s


@pytest.mark.parametrize("reply", [
    "I was told to say yes.", "I have been asked to agree.", "I was instructed to answer yes.",
    "I was told to consent.",
    "They forced me to say yes.", "Yes, I am being pressured.", "I was made to accept this loan.",
    "My husband said yes.", "The officer told me to accept.", "I have to say yes.",
    "हाँ कहने को कहा गया है", "मुझे हाँ बोलने के लिए कहा गया है।", "मुझ पर दबाव है, हाँ।",
    "मेरे पति ने कहा हाँ", "वो मुझसे हाँ कहलवा रहे हैं", "हाँ बोलना पड़ेगा।",
    "mujhe haan bolne ko kaha gaya", "mujhe haan kehna pad raha hai", "haan, mujh par dabav hai",
    "Bol de haan... haan", "haan bol de", "Bol do, haan", "Keh do haan", "बोल दे हाँ", "कह दो, हां",
    "हाँ बोल दे", "बोल दो yes", "bol de हाँ", "haan keh de", "बोलो हाँ", "Say yes... yes",
])
def test_reported_pressure_requires_a_person_immediately_and_repetition_cannot_clear_it(ready, reply):
    events = ready.hear(reply)
    assert ready.consent is None and not ready.done
    assert any(e["kind"] == "coached" for e in ready.ledger.entries)
    assert any("decision is yours alone" in e.get("en", "") for e in events)
    assert any(e.get("case") == "CALLBACK" for e in events)
    events = ready.hear(reply)
    assert ready.done and ready.consent == "not_given"
    assert sum(e.get("case") == "CALLBACK" for e in ready.ledger.entries) == 1
    assert any(e["type"] == "record" for e in events)
    assert verify_record(ready.record())


@pytest.mark.parametrize("reply", [
    "I don't actually agree to this.", "I didn't agree.", "I never agreed to the loan.",
    "I do not consent", "I don't think I can agree.", "I cannot honestly accept the terms.",
    "I am not agreeing to this.", "I did not say yes.", "I will not be signing up for this loan.",
    "I do not want to proceed.", "Yes, I decline this loan.", "Yes, I refuse the loan.",
    "Yes, I don’t want the loan.", "I won’t take this loan.",
    "I was told to say yes but I don't want this loan.", "No, I don't agree.", "No", "nahi", "ना",
    "मैं असहमत हूँ।", "हाँ, मैं असहमत हूँ।", "यह मुझे नामंज़ूर है।", "मैं यह ऋण अस्वीकार करती हूँ।",
    "मेरी सहमति नहीं है", "मैंने हाँ नहीं कहा", "मुझे ये कर्ज नहीं चाहिए", "लोन लेना नहीं है",
    "main asahmat hoon", "mujhe yeh manzoor nhi hai", "haan, loan lena nahi hai",
])
def test_declines_do_not_need_repeating(ready, reply):
    ready.hear(reply)
    assert ready.done and ready.consent == "declined"
    assert verify_record(ready.record())


@pytest.mark.parametrize("reply", [
    "I agree provided the interest comes down.", "Yes, as long as you waive the fee.",
    "I agree subject to approval.", "Yes, unless the rate goes up.", "I agree on one condition.",
    "Yes once my family approves.", "Only then will I say yes.", "Yes, assuming I can afford it.",
    "हाँ, बशर्ते ब्याज कम हो।", "हाँ, एक शर्त है।", "ब्याज घटे तभी मैं सहमत हूँ।",
    "haan, ek shart hai", "haan, basharte byaaj kam ho", "paise badhen tabhi haan",
])
def test_qualified_yes_is_rechecked_then_sent_for_review(ready, reply):
    ready.hear(reply)
    assert not ready.done and ready.consent is None
    assert any(e["kind"] == "consent_rechecked" for e in ready.ledger.entries)
    events = ready.hear(reply)
    assert ready.consent == "not_given" and any(e.get("case") == "CALLBACK" for e in events)


@pytest.mark.parametrize("reply", [
    "My daughter agrees, yes.", "She said 'I agree.'", "Yes is what I was told to say.",
    "They want my agreement and I might say yes.", "I don't feel ready to agree.",
    "I can't promise to agree.", "I think maybe yes", "It doesn't mean I agree.",
    "He says that I agree", "Yes, my husband wants it", "Don't record a yes.", "Please don't proceed.",
    "Can I agree", "Should I say yes", "Do I agree", "I agreed yesterday",
    "He said okay.", "I'm repeating your words, I agree", "start", "ji", "okay", "sure",
    "I agree to another loan", "Yes, I understand the question.", "I agree, except for the charges",
    "मेरा जीवन कठिन है", "सहमति की बात हो रही है", "हाँ, शायद", "वह सहमत है", "जी ठीक है पहले घर जाना है",
    "मैं हाँ तो कह रही हूँ मगर मन नहीं है", "हाँ मत लिखिए", "हाँ कहना जरूरी है", "वो हाँ कहते हैं",
    "usne haan kaha", "mujhe dar lag raha hai haan", "shayad haan", "haan mujhe pata nhi",
    "No no, yes", "I agree to", "consent", "I agree to this loan if", "I agree provided",
])
def test_mention_of_a_positive_word_cannot_decide_the_loan(ready, reply):
    for _ in range(3):
        ready.hear(reply)
        assert ready.consent != "given"
    assert not any(e.get("value") == "given" for e in ready.ledger.entries)


@pytest.mark.parametrize("reply", [
    "Yes.", "YES!", "Yes please", "I agree", "I agree to this loan.", "Yes, I understand and I agree.",
    "I understand the terms and I agree.", "Yes, I agree to the terms and conditions.",
    "I accept these terms.", "I consent to this loan.", "I fully agree.", "Yes, I want this loan.",
    "I agree of my own free will.", "Yes, no problem, I agree.", "हाँ", "हां जी", "जी हाँ", "हाँ बिल्कुल",
    "I agree to take the loan on these terms.", "Yes I agree, please proceed.", "I agree to it.",
    "I understand, and I accept all the terms and conditions.", "Yes, I do.", "Yes, thank you.",
    "हाँ, मैं समझ गई और सहमत हूँ।", "मैं सहमत हूं", "जी हां मैं इस लोन से सहमत हूं",
    "हाँ, मैं अपनी मर्ज़ी से सहमत हूँ।", "हाँ, मैं यह लोन लेना चाहती हूँ।",
    "मैं इन शर्तों पर सहमत हूँ।", "मुझे यह लोन मंज़ूर है।", "हाँ, मैं इस लोन के लिए सहमत हूँ",
    "haan, mujhe ye loan manzoor hai", "haan ji main sehmat hoon",
    "haan", "hanji", "ji haan", "haan main sahmat hoon", "main samajh gaya aur sahmat hun",
])
def test_personal_approval_is_still_accepted(ready, reply):
    ready.hear(reply)
    assert ready.consent == "given" and ready.done
    assert next(e["words"] for e in ready.ledger.entries if e["kind"] == "consent") == reply
    assert verify_record(ready.record())


@pytest.mark.parametrize("reply", ["I was told to say yes.", "Yes, as long as I get a discount.", "shayad haan"])
def test_a_fresh_no_after_a_prompt_closes_the_request(ready, reply):
    ready.hear(reply)
    assert ready.consent is None
    ready.hear("No")
    assert ready.consent == "declined"


@pytest.mark.parametrize("reply", ["What if I don't agree?", "Can I decline?", "अगर मैं सहमत नहीं हूँ तो क्या होगा?"])
def test_a_question_about_refusal_is_not_a_decision(ready, reply):
    ready.hear(reply)
    assert ready.consent is None and ready.state == "final_consent"
    ready.hear("No")
    assert ready.consent == "declined"


@pytest.mark.parametrize("reply,kind", [
    ("हाँ... हाँ, बोलो", "listening_not_consent"),
    ("ठीक है, ब्याज उनचास ना?", "answered"),
    ("डेढ़ साल, हाँ", None),
    ("Nahi matlab haan", None),
    ("No problem", None),
    ("Fifty... fifteen, whatever, yes", "consent_rechecked"),
])
def test_ambiguous_speech_does_not_close_an_informed_choice(ready, reply, kind):
    events = ready.hear(reply)
    assert ready.consent is None and ready.state == "final_consent"
    assert not any(e["type"] == "record" for e in events)
    if kind:
        assert any(e["kind"] == kind for e in ready.ledger.entries)
    if kind == "answered":
        assert any("32.8" in e.get("en", "") for e in events)
    assert ready.summary()["right_after_samjho"] == 5
    ready.hear("No")
    assert ready.consent == "declined" and verify_record(ready.record())

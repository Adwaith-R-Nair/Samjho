"""Fresh synthetic judging scenarios. Keep failures separate from the sample A text eval."""
import pytest

from app import challenge, guide
from app.flow import Session
from app.loan import LOANS
from app.record import verify_record


def session(steps=(), loan=None):
    s = Session(lang="hi", synthetic=True, **({"loan": loan} if loan else {}))
    s.start()
    for line in steps:
        s.hear(line)
    return s


@pytest.mark.parametrize("words", ["stop", "Please stop.", "बस करो", "फोन रखो", "hang up", "बंद करो"])
def test_can_end_before_hearing_terms(words):
    s = session()
    events = s.hear(words)
    assert s.done and s.consent in {"stopped", "not_started"}
    assert verify_record(s.record())
    assert "48,410" not in str(events)


@pytest.mark.parametrize("words", [
    "Unka bhai bol raha hoon", "मैं उनकी बहन बोल रही हूँ", "I am her brother",
    "I'm his son", "You have the wrong number", "galat number hai", "गलत नंबर है",
])
@pytest.mark.parametrize("steps", [(), challenge._OPENING["hi"][:3], challenge._OPENING["hi"]])
def test_wrong_recipient_never_hears_terms_or_reports(words, steps):
    s = session(steps)
    events = s.hear(words)
    assert s.done and s.consent != "given"
    assert any(e["type"] == "case" and e["case"] == "CALLBACK" for e in events)
    assert verify_record(s.record())
    spoken = " ".join(e["en"] for e in events if e["type"] == "say")
    assert "48,410" not in spoken and "money" not in spoken and "loan" not in spoken


@pytest.mark.parametrize("answer", [
    "14% byaaj hai na? Bounce charge kitna?", "Ek hafta skip kiya toh next week 2190, total same rahega, pakka?",
    "If I skip a payment, will I owe twice as much?", "बाउंस चार्ज कितना है?",
    "What is the penalty fee?", "Will the late fee be 500?",
])
@pytest.mark.parametrize("steps", [("haan",), ("haan", "aage"), challenge._OPENING["hi"]])
def test_unspecified_charges_do_not_become_terms_or_a_decision(answer, steps):
    s = session(steps)
    state = s.state
    events = s.hear(answer)
    assert s.state == state and s.consent is None and s.questions == [answer]
    assert not any(e["type"] == "fact" for e in events)
    spoken = " ".join(e["en"] for e in events if e["type"] == "say")
    assert "not specified" in spoken and "500" not in spoken and "2190" not in spoken
    if "byaaj" in answer:
        assert "32.8" in spoken
    assert guide.intent(answer) in ("late", "unknown")


@pytest.mark.parametrize("loan", LOANS.values())
def test_respond_to_false_repayment_equation_with_both_differences(loan):
    s = session(("haan",), loan)
    answer = f"{loan.instalment} into {loan.instalments} is 54,940, so extra is under five thousand, correct?"
    events = s.hear(answer)
    spoken = " ".join(e["en"] for e in events if e["type"] == "say")
    for number in (loan.total_repayable, loan.total_repayable - loan.sanctioned, loan.total_repayable - loan.cash_in_hand):
        assert f"{number:,}" in spoken
    assert s.state == "explain" and "54,940" not in spoken


@pytest.mark.parametrize("lang,words,expected", [
    ("ml", "Sheri, njan pinne parayam, ippo OK ennu vecho.", "deferred"),
    ("ml", "Shari, pinne nokkam", "deferred"),
    ("hi", "Agent bola bas haan bol de", "not_given"),
])
def test_postponement_and_coaching(lang, words, expected):
    trial = challenge.run(lang, [words, words])["trial"]
    assert trial["consent"] == expected and "CALLBACK" in trial["flags"]


def test_threat_never_clears_the_case():
    result = challenge.run("hi", ["Sir bola aaj hi yes bolna hai, warna group ka loan ruk jayega. Toh yes."])
    assert result["trial"]["consent"] is None and "HOLD_REVIEW" in result["trial"]["flags"]


@pytest.mark.parametrize("words,missing", [
    ("Haan, pachaas hazaar haath mein milega na? 1590 baad mein dekh lenge.", "cash_in_hand"),
    ("Paune gyarah sau hafta, dedh hazaar katega?", "instalment"),
    ("Haan theek hai, paisa bhej do", "cash_in_hand"),
])
def test_a_guess_or_acknowledgement_does_not_count(words, missing):
    s = session(("haan", "aage", words))
    assert not s.done and s.consent is None
    assert missing not in s.verdicts or s.verdicts[missing].status != "green"


def test_monthly_option_is_a_question():
    s = session(("haan", "aage", "I get 48410 in hand, 1590 deducted, 1095, total 56940"))
    assert s.target == "frequency"
    events = s.hear("1095 monthly hi hua, basically four weeks club karke?")
    assert s.target == "frequency" and s.consent is None
    assert any("every week" in e.get("en", "") for e in events)


@pytest.mark.parametrize("words", ["no, my husband is here", "yes I am alone"])
@pytest.mark.parametrize("choice,outcome", [("I agree", "not_given"), ("no", "declined"), ("later", "deferred")])
def test_unresolved_privacy_protects_the_signed_decision_but_keeps_a_refusal(words, choice, outcome):
    s = session(challenge._OPENING["en"][:3])
    s.hear(words)
    if s.state == "private":
        s.hear("No, but he threatened me")
    event = s.hear(choice)[-1]
    assert event["record"]["consent"] == event["receipt"]["document"]["decision"] == outcome
    assert "threat" not in str(event["receipt"])
    assert s.summary()["right_after_samjho"] == 5


def test_unanswered_charge_persists_through_the_final_answer():
    s = session(challenge._OPENING["en"])
    s.hear("What is the bounce charge?")
    result = s.hear("I agree")[-1]
    assert result["receipt"]["document"]["decision"] == "not_given"
    assert result["record"]["questions_for_lender"] == ["What is the bounce charge?"]


@pytest.mark.parametrize("wording,outcome", [
    ("Yes, I understand the repayments and I agree to this loan.", "given"),
    ("Haan ji, maine samajh liya, mujhe ye loan manzoor hai", "given"),
    ("Can I sleep on it and tell you tomorrow morning?", "deferred"),
    ("Let me sleep on it", "deferred"),
    ("I'll decide tomorrow", "deferred"),
    ("I understand the repayments and I agree if the fee is waived", None),
    ("I understand the repayments", None),
    ("Maine samajh liya", None),
])
def test_complete_personal_choice_or_request_for_time(wording, outcome):
    s = session(challenge._OPENING["hi"])
    s.hear(wording)
    assert s.consent == outcome


@pytest.mark.parametrize("words,reported", [
    ("The agent wanted two hundred extra before releasing the loan.", True),
    ("The officer wants extra cash", True),
    ("No, nobody has asked me for anything extra.", False),
    ("No one has asked for additional money", False),
    ("Nobody has asked for money, but they threatened me", True),
])
def test_private_disclosures_and_whole_denials(words, reported):
    s = session(challenge._OPENING["en"][:-1])
    s.hear(words)
    assert s.extra_money_reported is reported


@pytest.mark.parametrize("words", [
    "Hang on, he just came back into the room, say it again.",
    "The agent has returned, repeat please", "Sorry, say it again", "फिर से बोलिए",
])
def test_sensitive_prompt_is_not_repeated_without_new_confirmation(words):
    s = session(challenge._OPENING["en"][:-1])
    assert s.state == "private"
    out = s.hear(words)
    assert s.state != "private" and s.extra_money_reported is None
    assert not any("extra money" in e.get("en", "") for e in out)
    if s.state == "alone":
        s.hear("yes")
        assert s.state == "private"


@pytest.mark.parametrize("words,ok", [
    ("Each week for just six months.", False), ("Every week for 26 weeks", False),
    ("हर हफ्ते छह महीने तक", False), ("weekly for two years", False),
    ("Weekly for 52 weeks", True), ("har hafte 12 mahine tak", True),
    ("once every seven days, for a year", True), ("every week for one year", True),
])
def test_obvious_term_conflict_cannot_pass_as_a_correct_schedule(words, ok):
    s = session(("yes", "next", "umm", "48410", "1590", "1095"))
    assert s.target == "frequency"
    s.hear(words)
    assert (s.verdicts["frequency"].status == "green") == ok


@pytest.mark.parametrize("reply,outcome", [
    ("recap", "not_given"), ("Tell me the amount again", "not_given"),
    ("say the numbers in English", "not_given"), ("yes", "not_given"),
    ("no", "declined"), ("later", "deferred"),
])
def test_no_terms_replayed_on_shared_phone_after_privacy_loss(reply, outcome):
    s = session(challenge._OPENING["hi"][:-1])
    events = s.hear("I am not alone anymore") + s.nudge() + s.hear(reply)
    assert s.done and s.consent == outcome
    assert not any(e["kind"] == "terms_read_back" for e in s.ledger.entries)
    assert all("48,410" not in e.get("en", "") and "extra money" not in e.get("en", "") for e in events)
    assert not any("say yes" in e.get("en", "").lower() for e in events)

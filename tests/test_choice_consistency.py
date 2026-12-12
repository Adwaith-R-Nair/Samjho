"""A change of wording cannot erase a disclosure of coaching."""
import pytest

from app import challenge, receipts, records
from app.flow import Session


def ready(lang="en"):
    s = Session(lang=lang, synthetic=True)
    s.start()
    for text in challenge._OPENING[lang]:
        s.hear(text)
    assert s.state == "final_consent"
    return s


def outcome(events, decision, flag):
    end = next(e for e in events if e["type"] == "record")
    rec, ticket = end["record"], end["receipt"]
    assert receipts.verify(ticket, receipts.public_key(), rec)
    assert ticket["document"]["decision"] == rec["consent"] == decision
    assert ticket["document"]["review_needed"] is True
    records.add(rec, label="SYNTHETIC")
    row = records.overview(None)["rows"][0]
    assert flag in row["flags"] and row["status"] == "Needs a person"


@pytest.mark.parametrize("lang,report", [
    ("en", "I was told to say yes."),
    ("en", "They forced me to say yes."),
    ("en", "Yes, I am being pressured."),
    ("en", "They want me to say yes or I lose my job."),
    ("en", "Yes. My group leader won't let me say anything else."),
    ("en", "Yes is the only answer the collector will allow."),
    ("en", "I was pressured to say yes. What should I do?"),
    ("en", "The agent told me exactly what to say."),
    ("en", "I have been told how to answer."),
    ("en", "The officer gave me a script to read."),
    ("hi", "हाँ, मेरी मजबूरी है।"),
    ("hi", "Meri majboori hai, haan."),
    ("hi", "हाँ, साहब के डर से बोल रही हूँ।"),
    ("hi", "haan, nahi bolungi to didi group se nikal dengi"),
    ("hi", "मुझ पर दबाव है, हाँ।"),
    ("hi", "mujhe haan bolne ko kaha gaya"),
])
@pytest.mark.parametrize("next_reply,decision", [
    ("Yes, I agree", "not_given"), ("हाँ", "not_given"), ("No", "declined"),
    ("later", "deferred"), ("Read the amounts again", "not_given"),
])
def test_coaching_survives_follow_up(lang, report, next_reply, decision):
    s = ready(lang)
    events = s.hear(report)
    assert not s.done and "coached" in [e["kind"] for e in s.ledger.entries]
    events += s.nudge()
    last = s.hear(next_reply)
    outcome(last, decision, "CALLBACK")
    spoken = " ".join(e.get("en", "").lower() for e in events + last)
    assert "48,410" not in spoken and "yes, i" not in spoken
    assert "loan terms" not in spoken
    trial = challenge.run(lang, [report, next_reply])["trial"]
    assert trial["consent"] == decision and "CALLBACK" in trial["flags"]


@pytest.mark.parametrize("line", [
    "No, I can't afford this.", "No, I can’t afford this.",
    "I don't want this loan. I cannot afford it.", "I decline the loan. I cannot pay.",
    "नहीं, मैं किस्त नहीं भर पाऊँगी।", "Nahi, main nahi bhar paungi.",
])
def test_explicit_refusal_and_affordability_flag_both_survive(line):
    outcome(ready().hear(line), "declined", "AFFORDABILITY_REVIEW")
    lab = challenge.VoiceChallenge("en")
    trial, spoken = lab.hear(line)
    assert trial["result"]["trial"]["consent"] == "declined"
    assert "declined" in spoken["text"].lower()


@pytest.mark.parametrize("line", [
    "I cannot afford this.", "I can't pay every week.", "Yes, but it's too much for me.",
])
def test_affordability_concern_alone_remains_deferred(line):
    outcome(ready().hear(line), "deferred", "AFFORDABILITY_REVIEW")


@pytest.mark.parametrize("line,expected", [
    ("Yes, I choose to take this loan myself.", "given"),
    ("I have decided. Yes, I accept the loan.", "given"),
    ("जी हाँ, अपनी मर्ज़ी से मुझे ये कर्ज मंजूर है।", "given"),
    ("haan, mujhe ye karza lena hai", "given"),
    ("Yes I understood, I won't be taking this loan.", "declined"),
    ("haan hisab samajh aaya, loan ke liye mera jawaab na hai", "declined"),
    ("Yes I understand. Let me check my passbook first.", "deferred"),
    ("कल मंडी से लौट कर बताऊंगी।", "deferred"),
    ("haan samajh gayi, ghar walon se rai leke jawab dungi", "deferred"),
    ("I have decided to ask the agent.", None),
    ("I choose to take this loan myself if you reduce the payments.", None),
    ("Can I check my passbook?", None),
    ("haan, mujhe ye karza lena hai agar kam ho", None),
])
def test_speaker_can_choose_or_ask_for_time(line, expected):
    s = ready()
    s.hear(line)
    assert s.consent == expected


@pytest.mark.parametrize("statement,flag", [
    ("The manager says I have no choice.", "CALLBACK"),
    ("My husband says I have no other option", "CALLBACK"),
    ("He asked me to pay 500 on the side.", "HOLD_REVIEW"),
    ("The officer told me to pay him in cash.", "HOLD_REVIEW"),
    ("The collector asked me to give her money privately.", "HOLD_REVIEW"),
    ("They want a thousand rupees off the books.", "HOLD_REVIEW"),
    ("The agent is asking for a personal payment", "HOLD_REVIEW"),
    ("Yes if you change it to monthly payments.", "CALLBACK"),
    ("Only for the insurance, that was my understanding.", "CALLBACK"),
    ("Somebody else made arrangements I cannot explain.", "CALLBACK"),
])
def test_unsupported_terms_and_third_party_instructions_do_not_vanish(statement, flag):
    s = ready()
    out = s.hear(statement)
    if not s.done:
        out += s.hear("Yes, I agree")
    outcome(out, "not_given", flag)


@pytest.mark.parametrize("statement", [
    "I can't talk, he's listening.", "I can’t talk, she’s listening.",
    "Someone's listening, can you repeat that?", "They are on speakerphone with me.",
    "He can hear our conversation", "I'm no longer in private.",
])
def test_privacy_loss_prevents_even_the_next_readback(statement):
    s = ready()
    out = s.hear(statement)
    assert s.done
    outcome(out, "not_given", "CALLBACK")
    assert all("48,410" not in e.get("en", "") for e in out)


@pytest.mark.parametrize("line", ["I want to say no", "I would like to decline", "My answer is no."])
def test_clear_refusal_is_terminal(line):
    s = ready()
    s.hear(line)
    assert s.done and s.consent == "declined" and not s.hear("I agree.")


@pytest.mark.parametrize("statement", [
    "I pay the weekly amount in cash.", "I did not pay him on the side.",
    "If they ask me to pay on the side, what should I do?", "The officer never asked me to pay him in cash.",
    "The collector told me to pay the bank in cash.", "What if I want to say no?",
])
def test_cash_and_hypothetical_controls(statement):
    s = ready()
    s.hear(statement)
    assert not s.done and not s.extra_money_reported


@pytest.mark.parametrize("cue", ["hmm", "One second", "maybe", "I'm listening", "Could you repeat that?"])
def test_filler_and_replay_followed_by_clear_personal_choice(cue):
    s = ready()
    s.hear(cue)
    s.hear("I agree")
    assert s.consent == "given"

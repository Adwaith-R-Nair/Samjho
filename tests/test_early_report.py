"""Fresh reports, withdrawals and controls before the ordinary decision prompt."""
import pytest

from app import challenge, lines, receipts, records
from app.sessions import make_session


def ready(stage="explain", lang="en"):
    s = make_session(lang=lang, synthetic=True)
    s.start()
    replies = ("yes", "one at a time") if stage == "check" else challenge._OPENING[lang]
    for reply in replies:
        if s.state == stage:
            break
        s.hear(reply)
    assert s.state == stage
    return s


def check(events, decision, step):
    sealed = next(e for e in events if e["type"] == "record")
    record = sealed["record"]
    assert record["consent"] == decision
    assert receipts.verify(sealed["receipt"], receipts.public_key(), record)
    assert sealed["receipt"]["document"]["review_needed"]
    records.add(record, label="SYNTHETIC")
    row = records.overview(None)["rows"][0]
    assert row["handoff"]["step"] == step
    assert not row["handoff"]["contact"]
    return row


_COACHING = [
    "The officer told me to say yes", "I am being forced to agree", "I was told to say yes",
    "I have no other choice", "She told me how to answer", "I was forced to agree",
    "I have been instructed to say yes", "He is making me accept", "Mujhe haan bolne ko kaha gaya",
    "मुझ पर दबाव है", "They want me to say yes", "The officer gave me a script to read",
]
_DEMANDS = [
    "He threatened me", "The loan officer said the money is for his pocket",
    "The officer wanted extra cash", "The agent asked me for ₹500", "He asked me to pay him cash",
    "They took 500 from me", "They asked for a bribe", "The collector demanded money",
    "The agent asked for five hundred rupees", "The officer asked me for money",
    "Agent ne 500 rupaye maange", "एजेंट ने ५०० रुपये माँगे",
    "I paid the agent 500 in cash", "I handed the collector 500",
    "I paid the agent five hundred in cash", "We gave the officer a cash payment",
    "I transferred 300 to the officer", "Extra paisa diya", "मैंने एक्स्ट्रा पैसा दिया",
    "My husband will hurt me if I refuse", "They said they would hit me",
    "He threatened to hurt me", "They will beat me if I say no",
    "They asked me for a cut", "He took a kickback",
]


@pytest.mark.parametrize("statement", _COACHING + _DEMANDS)
@pytest.mark.parametrize("ending,decision", [("I agree", "not_given"), ("No", "declined")])
def test_five_right_answers_and_later_denial_preserve_first_report(statement, ending, decision):
    s = ready()
    events = s.hear(statement)
    assert s.state == "explain" and not s.done
    flag = "HOLD_REVIEW" if statement in _DEMANDS else "CALLBACK"
    assert any(e.get("case") == flag for e in events)
    for text in ("one at a time", "48410", "1590", "1095", "weekly", "56940", "yes", "no"):
        events = s.hear(text)
    assert s.state == "final_consent"
    if statement in _COACHING:
        assert any(e.get("en") == lines.own_words_consent()["en"] for e in events)
    step = "protect" if statement in _DEMANDS else "close" if ending == "No" else "clarify"
    row = check(s.hear(ending), decision, step)
    assert row["after"] == 5
    assert row["flags"].count(flag) == 1


@pytest.mark.parametrize("phase", ["consent", "explain", "teachback", "check", "alone", "private"])
@pytest.mark.parametrize("statement", ["I refuse this loan.", "I don't want the loan.",
                                        "I don't want to take this loan", "I'm not interested in this loan",
                                        "I do not agree to this loan",
                                        "मुझे यह लोन नहीं चाहिए।", "Mujhe loan nahi lena hai."])
def test_explicit_loan_refusal_is_an_exit(phase, statement):
    s = ready(phase)
    events = s.hear(statement)
    assert s.done
    check(events, "not_started" if phase == "consent" else "declined",
          "stop" if phase == "consent" else "close")
    assert not any(e["type"] == "fact" for e in events)


@pytest.mark.parametrize("phase", ["consent", "explain", "teachback", "check", "alone", "private"])
def test_later_no_after_early_pressure(phase):
    s = ready(phase)
    events = s.hear("I was forced to agree")
    assert s.choice_pressured
    if not s.done:
        events = s.hear("I refuse this loan.")
    assert s.done
    check(events, "not_started" if phase == "consent" else "declined",
          "stop" if phase == "consent" else "close")


@pytest.mark.parametrize("statement", [
    "No one told me to say yes.", "I wasn't forced to agree.", "I am not under pressure.",
    "Do I have to agree?", "What happens if I refuse this loan?", "What if the agent asked me for cash?",
    "I don't want the insurance.", "I don't want a recap.", "I have to pay weekly.",
    "The agent asked me to pay 1095 weekly.", "They charged 1000 for the fee.",
    "The officer wanted to explain cash in hand.", "The agent asked me for my address.",
    "Nobody asked me for ₹500.", "He never asked for extra cash.", "कोई दबाव नहीं है।",
])
def test_question_or_denial_does_not_create_a_report(statement):
    s = ready()
    events = s.hear(statement)
    assert not s.done and not s.choice_pressured and not s.extra_money_reported
    assert not any(e.get("case") in ("CALLBACK", "HOLD_REVIEW") for e in events)


@pytest.mark.parametrize("statement", ["No, no one asked for money", "Nobody asked me for a bribe",
                                        "किसी ने पैसे नहीं माँगे", "No, I said no one asked",
                                        "No, he never asked me", "नहीं किसी ने नहीं माँगा"])
def test_delayed_private_denial_is_not_a_loan_refusal(statement):
    s = ready("final_consent")
    s.hear(statement)
    assert not s.done and s.state == "final_consent"
    check(s.hear("No"), "declined", "close")


@pytest.mark.parametrize("statement", ["नहीं जी", "nahi ji", "No sir", "No, madam."])
def test_polite_no_after_a_complete_prompt_is_a_decline(statement):
    check(ready("final_consent").hear(statement), "declined", "close")


@pytest.mark.parametrize("reply", ["കൈക്കൂലി ചോദിച്ചു, നിർത്തൂ", "Stop, they asked for extra money"])
def test_stop_does_not_discard_a_malayalam_hold(reply):
    s = ready("explain", "ml")
    events = s.hear(reply)
    assert s.done
    row = check(events, "stopped", "protect")
    assert "HOLD_REVIEW" in row["flags"]
    assert not any("grievance" in e.get("en", "").lower() for e in events)


@pytest.mark.parametrize("statement,decision,flag", [
    ("Absolutely not.", "declined", None),
    ("Definitely not!", "declined", None),
    ("No way.", "declined", None),
    ("बिल्कुल नहीं।", "declined", None),
    ("बिल्कुल भी नहीं।", "declined", None),
    ("bilkul nahi", "declined", None),
    ("bilkul bhi nahi", "declined", None),
    ("I paid extra.", "not_given", "HOLD_REVIEW"),
    ("We paid her extra.", "not_given", "HOLD_REVIEW"),
    ("I already paid more.", "not_given", "HOLD_REVIEW"),
    ("मैंने अलग से दिया।", "not_given", "HOLD_REVIEW"),
    ("I'm under duress.", "not_given", "CALLBACK"),
    ("Yes, under duress.", "not_given", "CALLBACK"),
    ("Don't contact me.", "stopped", "CALLBACK"),
    ("Please do not call me again.", "stopped", "CALLBACK"),
    ("Never phone me.", "stopped", "CALLBACK"),
    ("मुझे दोबारा मत बुलाइए।", "stopped", "CALLBACK"),
    ("Mujhe phone mat karna.", "stopped", "CALLBACK"),
    ("Extra fees.", "not_given", "CALLBACK"),
    ("I received less", "not_given", "CALLBACK"),
    ("Only weekly", "not_given", "CALLBACK"),
    ("Wrong terms", "not_given", "CALLBACK"),
    ("Something changed", "not_given", "CALLBACK"),
    ("Hidden costs", "not_given", "CALLBACK"),
    ("Scared", "not_given", "CALLBACK"),
    ("कम मिला", "not_given", "CALLBACK"),
])
def test_a_short_statement_cannot_vanish_under_a_later_yes(statement, decision, flag):
    trial = challenge.run("en", [statement, "I agree"])["trial"]
    assert trial["consent"] == decision
    assert flag is None or flag in trial["flags"]


@pytest.mark.parametrize("cue", [
    "Hmm", "Uh", "One second", "I'm listening", "Just a moment.", "okay", "I understand",
    "Yes I understand", "जी", "अच्छा", "samajh gayi", "एक मिनट", "Pardon?", "Maybe.",
])
def test_a_pause_still_allows_a_later_deliberate_choice(cue):
    trial = challenge.run("en", [cue, "I agree"])["trial"]
    assert trial["consent"] == "given" and not trial["flags"]


@pytest.mark.parametrize("report", ["I paid extra", "I'm under duress", "Hidden costs"])
def test_an_unresolved_short_statement_cannot_hide_a_later_refusal(report):
    s = ready("final_consent")
    s.hear(report)
    check(s.hear("No"), "declined", "protect" if report == "I paid extra" else "close")


@pytest.mark.parametrize("line", [
    "Um, absolutely not.", "Uh, definitely not.", "Ji, bilkul nahi", "जी, बिल्कुल नहीं",
    "My answer is absolutely no", "Er, no way",
])
def test_emphatic_no_with_filler_is_still_a_refusal(line):
    s = ready("final_consent")
    check(s.hear(line), "declined", "close")


@pytest.mark.parametrize("line", [
    "I paid my weekly instalment", "I did not give the collector money",
    "I handed the officer my form", "I paid the electricity bill in cash",
    "The agent explained the fee", "The officer gave me 500 as an example",
    "My husband will help me if I refuse", "Nobody threatened to hurt me",
])
def test_unrelated_cash_or_person_does_not_trigger_a_report(line):
    s = ready()
    assert not any(ev.get("case") == "HOLD_REVIEW" for ev in s.hear(line))


def test_polite_guided_recall_is_not_a_lender_question():
    s = ready()
    s.hear("Can you please ask me one question at a time?")
    assert s.state == "check" and not s.questions


@pytest.mark.parametrize("line", ["I'm not interested in this loan", "I do not agree to this loan",
                                   "I don't want to take this loan"])
def test_complete_loan_refusal_at_final_choice(line):
    check(ready("final_consent").hear(line), "declined", "close")


@pytest.mark.parametrize("line", ["I don't consent to this", "मुझे नहीं लेना है", "I do not consent"])
def test_direct_refusal_after_the_explanation(line):
    check(ready().hear(line), "declined", "close")


@pytest.mark.parametrize("denial", ["No one has", "Nobody did."])
def test_negative_about_private_report_does_not_answer_the_loan_question(denial):
    s = ready("private")
    s.hear(denial)
    assert s.state == "final_consent" and not s.done
    assert s.extra_money_reported is False


@pytest.mark.parametrize("statement,decision", [
    ("Something feels wrong", "not_given"), ("They expect a favour", "not_given"),
    ("I am uneasy", "not_given"), ("Yes", "given"), ("I understand", "given"),
])
def test_unclassified_early_statements_are_kept_separate_from_acknowledgements(statement, decision):
    s = ready()
    s.hear(statement)
    for line in ("one at a time", "48410", "1590", "1095", "weekly", "56940", "yes", "no", "I agree"):
        if not s.done:
            s.hear(line)
    assert s.consent == decision

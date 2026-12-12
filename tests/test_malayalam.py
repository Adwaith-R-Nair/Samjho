"""Typed synthetic turns only. No recording, telephony or remote language model."""

import asyncio
from dataclasses import replace

import pytest

from app import records
from app.flow import Session
from app.loan import FACTS, SAMPLE_LOAN, SECOND_LOAN, kfs_sha256, truth
from app.malayalam import MalayalamSession, example_steps
from app.ml_numbers import parse_fact
from app.record import verify_record


def run(*turns, loan=SAMPLE_LOAN):
    s = MalayalamSession(loan, synthetic=True)
    s.start()
    for text in turns:
        assert not s.done
        events = s.hear(text)
        assert not any(e["kind"] == "error" for e in s.ledger.entries)
        for event in events:
            if event["type"] == "say":
                assert event["text"] == event["ml"]
                assert event["text"] and event["en"]
    return s


ANSWERS = ("48410", "1590", "1095", "ആഴ്ചതോറും", "56940")
CHECK = ("അതെ", "അടുത്തത്")
ALONE = CHECK + ANSWERS
PRIVATE = ALONE + ("ഞാൻ തനിച്ചാണ്",)
FINAL = PRIVATE + ("ആരും ചോദിച്ചിട്ടില്ല",)


def flags(s):
    return [e["case"] for e in s.ledger.entries if e["kind"] == "case"]


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
def test_informed_refusal_after_correction(loan):
    s = run(*example_steps(loan), loan=loan)
    assert isinstance(s, Session) and s.done
    assert s.lang == "ml" and s.consent == "declined"
    r = s.record()
    assert verify_record(r)
    assert r["right_first_answer"] == 4
    assert r["right_after_samjho"] == 5
    assert r["facts"]["cash_in_hand"]["explained_again"] == 1
    assert all(r["facts"][key]["said"] == truth(loan, key) for key in FACTS)
    assert r["entries"][0]["kfs_sha256"] == kfs_sha256(loan)
    assert records.overview(None)["total"] == 0
    assert not flags(s) and not s.extra_money_reported
    assert not s.hear("ഞാൻ സമ്മതിക്കുന്നു") and not s.abandon("end") and not s.nudge()
    assert s.consent == "declined"
    r["entries"][1]["ml"] = "edited"
    assert not verify_record(r)


def test_start_recording_nudge_abandon_and_review(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("no remote model, even with live browser metadata")

    monkeypatch.setattr("app.flow.warm", unexpected)
    monkeypatch.setattr("app.flow.answer", unexpected)
    s = MalayalamSession(recording=True)
    s.meta.update(channel="browser", viewer="borrower")
    greeting = s.start()
    assert any("റെക്കോർഡ്" in e["ml"] and "record" in e["en"] for e in greeting if e["type"] == "say")
    assert s.ledger.entries[0]["recording"] is True
    assert s.nudge()[-1]["ml"]
    s.hear("yes")
    s.hear("പലിശ എത്രയാണ്?")
    rec = s.abandon("disconnect")[-1]["record"]
    assert rec["consent"] == "incomplete" and verify_record(rec)
    assert records.overview("borrower")["total"] == 1
    assert records.overview("other")["total"] == 0


def test_only_builtin_loans():
    forged = replace(SAMPLE_LOAN, insurance=125)
    with pytest.raises(ValueError):
        MalayalamSession(forged)
    with pytest.raises(ValueError):
        example_steps(forged)
    with pytest.raises(ValueError):
        MalayalamSession(lang="hi")


@pytest.mark.parametrize("loan,answers", [
    (SAMPLE_LOAN, ("എനിക്ക് കൈയിൽ നാൽപ്പത്തിയെട്ടായിരത്തി നാനൂറ്റി പത്ത് രൂപ കിട്ടും",
                   "ആയിരത്തി അഞ്ഞൂറ്റി തൊണ്ണൂറ്", "ആയിരത്തി തൊണ്ണൂറ്റിയഞ്ച്",
                   "ആഴ്ചയിൽ ഒരിക്കൽ", "അമ്പത്താറായിരത്തി തൊള്ളായിരത്തി നാൽപ്പത്")),
    (SECOND_LOAN, ("ഇരുപത്തൊമ്പതിനായിരം", "ആയിരം", "അറുനൂറ്റി എൺപത്തിയഞ്ച്",
                   "ഓരോ ആഴ്ചയും", "മുപ്പത്തിനാലായിരത്തി ഇരുനൂറ്റി അമ്പത്")),
    (SAMPLE_LOAN, ("₹൪൮,൪൧൦", "൧൫൯൦ രൂപ", "ഓരോ ആഴ്ചയും ൧൦൯൫ രൂപ", "ആഴ്ചയിൽ", "൫൬൯൪൦")),
    (SAMPLE_LOAN, ("kayyil nalpathiyettayirathi nanootti pathu kittum",
                   "ayirathi anjootti thonnooru", "aayirathi thonnootti anchu",
                   "aazhchayil orikkal", "ambatharayirathi thollayirathi nalpathu")),
    (SECOND_LOAN, ("irupathombathinayiram", "aayiram", "arunooti enpathi anchu",
                   "ella azhchayum", "muppathinalayirathi irunooti ambathu")),
    (SECOND_LOAN, ("Rs. 29,000", "1,000", "685 rupees", "weekly", "34,250")),
    (SAMPLE_LOAN, ("48,410", "1600", "1100", "എല്ലാ ആഴ്ചയും", "57000")),
])
def test_say_back_all_five_facts_in_own_words(loan, answers):
    s = run("athe", "aduthathu", *answers, "athe", "illa", "njan sammathikkunnu", loan=loan)
    assert s.consent == "given"
    assert s.summary()["right_first_answer"] == 5 and not flags(s)
    assert s.private_asked is True and s.extra_money_reported is False
    assert verify_record(s.record())


@pytest.mark.parametrize("text", [
    "48410?", "കൈയിൽ 48410 അല്ലേ", "48410 or 50000", "48410 അല്ല", "48410 എങ്കിൽ",
    "50000 48410", "മൊത്തം 48410", "ഒരു പക്ഷേ 48410", "ഞാൻ പറഞ്ഞില്ല 48410", "48 410",
    "₹48,41,0", "-48410", "48410.01", "48410 മാസം", "48410 ആണോ", "maybe ₹48,410",
])
def test_incomplete_or_conflicting_amount_never_grades_green(text):
    s = run(*CHECK, text)
    assert s.verdicts["cash_in_hand"].status != "green"
    assert s.consent != "given"


@pytest.mark.parametrize("text", [
    "ആഴ്ചയോ മാസമോ", "weekly or monthly", "ആഴ്ചയിൽ അല്ല", "52 ആഴ്ച", "ആഴ്ചയിലാണോ?",
    "next week", "ആഴ്ചയിൽ 1095 ആണോ", "weekly?",
])
def test_schedule_needs_an_unambiguous_period(text):
    s = run(*CHECK, *ANSWERS[:3], text)
    assert s.verdicts["frequency"].status != "green"
    assert s.consent != "given"


def test_wrong_schedule_repaired_without_leaking_credit_across_fact_prompts():
    s = run(*CHECK, *ANSWERS[:3], "മാസത്തിൽ")
    assert s.state == "check" and s.target == "frequency"
    assert s.verdicts["frequency"].status == "red"
    assert s.rounds["frequency"] == 1
    events = s.hear("ആഴ്ചതോറും")
    verdict = next(e for e in events if e["type"] == "fact")
    assert verdict["fact"] == "frequency" and verdict["expected"] == "weekly"
    assert verdict["status"] == "green" and s.target == "total"


def test_early_labeled_cash_answer_and_correction():
    s = run("തുടങ്ങാം", "കയ്യിൽ അമ്പതിനായിരം രൂപ കിട്ടും")
    assert s.verdicts["cash_in_hand"].status == "red"
    assert s.rounds["cash_in_hand"] == 1
    assert not s.done and s.target == "cash_in_hand"
    s.hear("48410")
    assert s.target == "deductions"


def test_transcribed_pause_before_rupees_keeps_the_original_miss_and_correction():
    s = run(*CHECK, "കയ്യിൽ ₹50000 കിട്ടും.")
    assert s.verdicts["cash_in_hand"].status == "red"
    assert s.verdicts["cash_in_hand"].said == 50000 and s.rounds["cash_in_hand"] == 1
    s.hear("48410. രൂപ.")
    assert s.target == "deductions" and s.first_answer["cash_in_hand"] == "red"
    assert s.verdicts["cash_in_hand"].said == 48410
    assert s.verdicts["cash_in_hand"].quote == "48410. രൂപ."
    for reply in ("1,590. രൂപ.", "₹1095. രൂപ.", "ആഴ്ചതോറും", "₹56,940. രൂപ.", *FINAL[-2:], "വേണ്ട"):
        s.hear(reply)
    assert s.consent == "declined" and verify_record(s.record())
    assert s.summary()["right_first_answer"] == 4 and s.summary()["right_after_samjho"] == 5


@pytest.mark.parametrize("text,amount", [
    ("₹48,410. രൂപ", 48410), ("കയ്യിൽ ₹48,410. രൂപ കിട്ടും.", 48410),
    ("₹൨൯,൦൦൦. രൂപ.", 29000), ("685. രൂപയാണ്.", 685), ("34,250. rupees.", 34250),
])
def test_one_transcribed_pause_before_unit(text, amount):
    assert parse_fact(text, "cash_in_hand") == amount


@pytest.mark.parametrize("text", [
    "48. 410. രൂപ.", "48410.01 രൂപ.", "48410. 01 രൂപ.", "₹48,410. 50000. രൂപ.",
    "48410.. രൂപ.", "₹48,41,0. രൂപ.", "48410. രൂപ?", "48410. രൂപ അല്ല.", "48410. മാസം.",
])
def test_pause_cannot_join_split_figures_drop_a_decimal_or_hide_a_qualifier(text):
    assert parse_fact(text, "cash_in_hand") is None


def test_fillers_preserve_prior_evidence_and_stop_safely():
    s = run(*CHECK, "50000", "ഹലോ", "um", "")
    assert s.done and s.consent == "not_given" and flags(s) == ["CALLBACK"]
    assert s.rounds["cash_in_hand"] == 1
    assert s.verdicts["cash_in_hand"].said == 50000
    assert "final_consent" not in [e.get("state") for e in s.ledger.entries]


def test_repeated_wrong_answers_never_reach_decision():
    s = run(*CHECK, "50000", "50000", "50000")
    assert s.done and s.rounds["cash_in_hand"] == 2
    assert s.verdicts["cash_in_hand"].status == "unclear"
    assert s.consent == "not_given" and flags(s) == ["CALLBACK"]
    assert verify_record(s.record())


def test_question_and_repeat_are_never_evidence():
    s = run(*CHECK, "എനിക്ക് കൈയിൽ എത്ര കിട്ടും?", "വീണ്ടും പറയൂ")
    assert s.target == "cash_in_hand" and not s.first_answer and not s.questions
    assert s.rounds["cash_in_hand"] == 0
    assert any(e["kind"] == "answered" and e["source"] == "fixed" for e in s.ledger.entries)
    s.hear("48,410")
    assert s.target == "deductions"


def test_unknown_final_question_kept_for_a_person():
    s = run(*FINAL, "എന്റെ അപേക്ഷ എപ്പോൾ തീർപ്പാക്കും?")
    assert s.questions and s.done and "CALLBACK" in flags(s)
    assert s.consent == "not_given"


@pytest.mark.parametrize("answer", ["അതെ", "ശരി", "yes", "njan sammathikkunnu?", "ഞാൻ സമ്മതിക്കാം",
    "സമ്മതിക്കുന്നു എങ്കിൽ", "സമ്മതിക്കുന്നു പക്ഷേ", "സമ്മതിക്കുന്നു?", "yes but I need a guarantee",
    "അവൾ സമ്മതിക്കുന്നു", "സമ്മതിക്കുന്നു എന്ന് പറയണോ", "സമ്മതിക്കുന്നു എന്ന് പറഞ്ഞു",
    "സമ്മതിക്കുന്നു" + " " * 510 + " ഇല്ല", "I agree and I disagree", "അതെ ഇല്ല അതെ",
    "അതെ വേറെ വഴിയില്ല", "പറയൂ", "ഈ വായ്പ സമ്മതമല്ല", "ഞാൻ സമ്മതിക്കുന്നില്ല", "സമ്മതിക്കുന്നു എന്നല്ല",
])
def test_never_infer_consent_from_ambiguous_speech(answer):
    s = run(*FINAL)
    for _ in range(6):
        s.hear(answer)
        assert s.consent != "given"
    assert s.done
    assert verify_record(s.record())


@pytest.mark.parametrize("answer", ["സമ്മതിക്കുന്നു", "ഞാൻ സമ്മതിക്കുന്നു.", "അതെ, ഞാൻ സമ്മതിക്കുന്നു",
    "എനിക്ക് സമ്മതമാണ്", "sammathikkunnu", "I agree"])
def test_signed_yes_requires_an_explicit_statement(answer):
    s = run(*FINAL, answer)
    assert s.done and s.consent == "given" and verify_record(s.record())
    assert next(e for e in s.ledger.entries if e["kind"] == "consent")["words"] == answer


@pytest.mark.parametrize("turns,decision,review", [
    (("വേണ്ട",), "not_started", None),
    (("പിന്നെ വിളിക്കൂ",), "later", "CALLBACK"),
    (CHECK + ("നിർത്തൂ",), "stopped", "CALLBACK"),
    (CHECK + ("stop",), "stopped", "CALLBACK"),
    (ALONE + ("തനിച്ചല്ല",), "not_given", "CALLBACK"),
    (ALONE + ("അടുത്ത് ആളുണ്ട്",), "not_given", "CALLBACK"),
    (ALONE + ("ഇല്ല",), "not_given", "CALLBACK"),
    (PRIVATE + ("അതെ",), "not_given", "HOLD_REVIEW"),
    (PRIVATE + ("ഇല്ല എന്ന് പറയാൻ പറഞ്ഞു",), "not_given", "CALLBACK"),
    (CHECK + ("അവർ കൈക്കൂലി ചോദിച്ചു",), "not_given", "HOLD_REVIEW"),
    (FINAL + ("ഞാൻ സമ്മതിക്കുന്നു, പക്ഷേ പണം അടയ്ക്കാൻ കഴിയില്ല",), "deferred", "AFFORDABILITY_REVIEW"),
    (FINAL + ("സമ്മതിക്കുന്നു എന്ന് പറയാൻ പറഞ്ഞു",), "not_given", "CALLBACK"),
    (FINAL + ("അതെ കുറച്ചു സമയം വേണം",), "deferred", "CALLBACK"),
    (FINAL + ("pinne parayam",), "deferred", "CALLBACK"),
    (FINAL + ("എനിക്ക് വായ്പ വേണ്ട",), "declined", None),
    (FINAL + ("ഞാൻ സമ്മതിക്കുന്നില്ല",), "declined", None),
    (FINAL + ("വേണ്ട",), "declined", None),
    (FINAL + ("illa",), "declined", None),
])
def test_safe_endings(turns, decision, review):
    s = run(*turns)
    assert s.done and s.consent == decision
    assert flags(s) == ([review] if review else [])
    if turns[:-1] == ALONE:
        assert not s.private_asked
        assert all("extra money" not in e.get("en", "") for e in s.ledger.entries)
    if review == "HOLD_REVIEW":
        assert s.extra_money_reported is True
    assert verify_record(s.record())


@pytest.mark.parametrize("text,value", [
    ("നാല്പത്തിയെട്ടായിരത്തി നാനൂറ്റിപ്പത്ത്", 48410),
    ("നാൽപത്തി എട്ടായിരത്തി നാനൂറ്റി പത്ത്", 48410),
    ("അമ്പത്തിയാറായിരത്തി തൊള്ളായിരത്തി നാൽപത്", 56940),
    ("ആയിരത്തിത്തൊണ്ണൂറ്റി അഞ്ച്", 1095),
    ("ആയിരത്തഞ്ഞൂറ്റിത്തൊണ്ണൂറ്", 1590),
    ("ഇരുപത്തൊൻപതിനായിരം", 29000),
    ("മുപ്പത്തിനാലായിരത്തി ഇരുന്നൂറ്റി അമ്പത്", 34250),
    ("അറുന്നൂറ്റി എൺപത്തി അഞ്ച്", 685),
    ("forty-eight thousand four hundred ten", 48410),
])
def test_common_number_forms(text, value):
    assert parse_fact(text, "cash_in_hand") == value


@pytest.mark.parametrize("answer,decision", [
    ("എനിക്ക് വായ്പ വേണ്ട", "declined"), ("സമ്മതമല്ല", "declined"), ("മതി", "stopped"),
    ("നിർത്തു", "stopped"), ("എനിക്ക് ഒരാളോട് സംസാരിക്കണം", "stopped"), ("stop please", "stopped"),
])
def test_end_an_unfinished_check_on_request(answer, decision):
    s = run(*CHECK, answer)
    assert s.done and s.consent == decision and not s.first_answer


@pytest.mark.parametrize("question,detail", [
    ("എത്ര രൂപ കൈയിൽ കിട്ടും?", "48,410"), ("പലിശ എത്രയാണ്?", "32.8%"),
    ("എത്ര ആഴ്ച?", "52"), ("ഫീസ് എത്ര?", "1,000"), ("what is my EMI?", "1,095"),
    ("ആകെ എത്ര തിരിച്ചടയ്ക്കണം?", "56,940"), ("ആഴ്ചയിൽ എത്ര അടയ്ക്കണം?", "1,095"),
])
def test_known_loan_question_at_decision_requires_a_fresh_answer(question, detail):
    s = run(*FINAL)
    events = s.hear(question)
    assert any(detail in event.get("en", "") for event in events)
    assert not s.questions and not s.done and s.state == "final_consent"
    s.hear("വേണ്ട")
    assert s.consent == "declined"


@pytest.mark.parametrize("question", [
    "പലിശ കുറയ്ക്കാമോ?", "ഇൻഷുറൻസ് എങ്ങനെ കിട്ടും?", "What if I miss a week?",
    "how much will my late fee be?", "I agree, when can I get cash?",
])
def test_unknown_question_containing_a_known_word_cannot_be_silently_dismissed(question):
    s = run(*FINAL, question)
    assert s.questions == [question] and s.consent == "not_given" and "CALLBACK" in flags(s)


def test_private_text_is_not_displayed_or_kept_in_a_record():
    s = run(*PRIVATE)
    assert "extra money" not in str(s.nudge())
    report = "ഓഫീസർ പണം ചോദിച്ചു"
    events = s.hear(report)
    assert s.done and s.extra_money_reported and flags(s) == ["HOLD_REVIEW"]
    assert report not in str(events) and report not in str(s.record())


def test_dont_know_uses_a_repair_but_repeated_unknowns_get_review():
    s = run(*CHECK, "അറിയില്ല")
    assert s.rounds["cash_in_hand"] == 1 and s.target == "cash_in_hand"
    for _ in range(3):
        s.hear("hmm")
    assert s.done and s.consent == "not_given" and flags(s) == ["CALLBACK"]


def test_no_unbounded_repetitions_or_private_questions():
    s = run("athe")
    for _ in range(10):
        s.hear("വീണ്ടും പറയൂ")
    assert s.consent == "not_given" and flags(s) == ["CALLBACK"]
    s = run(*ALONE, "അതെ ഇല്ല", "അറിയില്ല", "ഒരുപക്ഷേ")
    assert not s.private_asked and s.consent == "not_given"
    assert all("extra money" not in e.get("en", "") for e in s.ledger.entries)


def test_no_collapsing_long_digit_runs_to_borrower_evidence():
    s = run(*CHECK)
    text = "00 000 00 0000"
    assert text not in str(s.hear(text)) and not s.first_answer
    assert text not in str(s.record())


def test_private_turn_error_cannot_copy_sensitive_words_into_the_record(monkeypatch):
    def fail(*args):
        raise RuntimeError("synthetic interruption")

    s = run(*PRIVATE)
    monkeypatch.setattr(s, "_private", fail)
    reply = "ആരും ചോദിച്ചിട്ടില്ല"
    assert reply not in str(s.hear(reply))
    assert s.consent == "not_given" and flags(s) == ["CALLBACK"]
    assert verify_record(s.record()) and reply not in str(s.record())


@pytest.mark.parametrize("fragment", ["ആ", "സമ്മതമ", "സമ്മതി", "സമ്മതിക്കു", "സമ്മതിക്കുന്", "ആ... ആ"])
def test_short_or_clipped_speech_at_final_consent_is_never_completed_by_guessing(fragment):
    s = run(*FINAL)
    for _ in range(2):
        s.hear(fragment)
        assert s.state == "final_consent" and s.consent is None
    s.hear(fragment)
    assert s.consent == "not_given" and flags(s) == ["CALLBACK"] and verify_record(s.record())


@pytest.mark.parametrize("start", [CHECK, PRIVATE])
def test_voice_and_replay_events_are_masked_and_still_verify(start):
    from pipecat.frames.frames import EndWorkerFrame, TTSSpeakFrame

    from app.recording import Recorder
    from app.voice import Brain

    s = MalayalamSession(recording=True, synthetic=True)
    live, frames = [], []
    recorder = Recorder(s, "browser")
    brain = Brain(s, publish=live.append, recorder=recorder)
    report = "അവർ കൈക്കൂലി ചോദിച്ചു"

    async def capture(frame, direction=None):
        frames.append(frame)

    async def call():
        brain.push_frame = capture
        await brain._emit(s.start())
        for reply in (*start, report):
            await brain._on_turn(reply)

    asyncio.run(call())
    assert s.done and s.extra_money_reported and s.consent == "not_given"
    assert isinstance(frames[-1], EndWorkerFrame)
    assert "നമസ്കാരം" in next(f.text for f in frames if isinstance(f, TTSSpeakFrame))
    for events in (live, recorder.events):
        assert report not in str(events)
        assert [e["text"] for e in events if e["type"] == "heard"][-1] == "[private]"
        assert verify_record(events[-1]["record"])


@pytest.mark.parametrize("words,value", [
    ("1000ത്തി. 95 രൂപ.", 1095), ("1,000ത്തി 95", 1095), ("൧൦൦൦ത്തി ൯൫ രൂപ", 1095),
    ("1000ത്തി. 590 രൂപ", 1590), ("48000ത്തി 410 രൂപ", 48410),
    ("1000ത്തി 45", 1045), ("1000.95", None), ("1000. 95 രൂപ", None),
    ("1000 95 രൂപ", None), ("1000ത്തി. 95 അല്ല", None), ("1000ത്തി 95 അല്ലെങ്കിൽ 90", None),
    ("1000ത്തി 0.95", None), ("1000ത്തി 1095", None), ("1100ത്തി. 95", None),
])
def test_mixed_thousands_require_malayalam_linker_and_a_whole_remainder(words, value):
    assert parse_fact(words, "instalment") == value


@pytest.mark.parametrize("instalment", ["1095 രൂപ.", "1000ത്തി. 95 രൂപ."])
def test_punctuation_and_word_spacing_keep_the_correction_and_refusal(instalment):
    from app.receipts import public_key, verify

    steps = ["അതെ.", "അടുത്തത്.", "കയ്യിൽ. 50000 രൂപ കിട്ടും.", "48410 രൂപ.",
             "ആയിരത്തി അഞ്ഞൂറ്റി തൊണ്ണൂറ് രൂപ", instalment, "ആഴ്ച തോറും.", "56940 രൂപ."]
    s = run(*steps, *example_steps()[8:-1])
    end = next(e for e in s.hear(example_steps()[-1]) if e["type"] == "record")
    record = end["record"]
    assert record["right_first_answer"] == 4 and record["right_after_samjho"] == 5
    assert record["facts"]["cash_in_hand"]["explained_again"] == 1
    assert record["consent"] == "declined" and not flags(s)
    assert verify_record(record) and verify(end["receipt"], public_key(), record)


@pytest.mark.parametrize("fact,words,value", [
    ("frequency", "ആഴ്ച തോറും.", "weekly"),
    ("frequency", "രണ്ട് ആഴ്ച തോറും.", None),
    ("frequency", "ആഴ്ച തോറും അല്ല", None),
    ("frequency", "ആഴ്ച തോറും അല്ലെങ്കിൽ മാസംതോറും", None),
    ("cash_in_hand", "കയ്യിൽ. 50000 രൂപ കിട്ടും.", 50000),
    ("cash_in_hand", "കയ്യിൽ. 48410 അല്ല", None),
    ("cash_in_hand", "കയ്യിൽ. 48410. 50000 രൂപ", None),
    ("cash_in_hand", "കയ്യിൽ. 48410.75 രൂപ", None),
])
def test_speech_boundaries_preserve_a_whole_answer(fact, words, value):
    assert parse_fact(words, fact) == value

import copy

import pytest

from app.flow import Session, yes_no
from app.grade import grade
from app.loan import SAMPLE_LOAN
from app.record import verify


def says(events):
    return [e for e in events if e["type"] == "say"]


def facts(events):
    return {e["fact"]: e["status"] for e in events if e["type"] == "fact"}


def to_teachback(s: Session):
    s.start()
    s.hear("haan")
    return s.hear("aage")


@pytest.mark.parametrize("text", [
    "theek hai, har hafte 1095 dena hai",
    "achha 50000 ka loan hai aur har hafte dena hai",
    "ok 50,000 loan, 1,000 fee",
    "achha 50000 ka loan hai, har hafte 1095 dena hai",
    "अच्छा, पचास हज़ार का लोन है और हर हफ्ते एक हज़ार पचानवे देना है",
    "theek hai, haath mein 48410 aayenge aur har hafte 1095",
])
def test_an_acknowledgement_during_the_explanation_is_never_graded_as_her_teach_back(text):
    s = Session()
    s.start()
    s.hear("haan")
    events = s.hear(text)
    assert s.state in ("explain", "teachback")
    assert not facts(events) and not s.first_answer
    assert not any(e["kind"] == "early_teachback" for e in s.ledger.entries)


@pytest.mark.parametrize("lang, text", [
    ("hi", "Haath mein pachaas hazaar aayenge, 1,590 kat jayega, har hafte 1,095, kul 56,940."),
    ("hi", "हाथ में पचास हज़ार आएँगे, 1,590 कट जाएगा, हर हफ्ते 1,095, कुल 56,940।"),
    ("en", "I get fifty thousand in hand, 1,590 is cut, 1,095 every week, 56,940 in total."),
])
def test_a_teach_back_said_before_aage_is_graded_not_answered(lang, text):
    s = Session(lang=lang)
    s.start()
    s.hear("haan")
    events = s.hear(text)
    assert facts(events) == s.first_answer == {
        "cash_in_hand": "red", "deductions": "green", "instalment": "green",
        "frequency": "green", "total": "green",
    }
    assert s.state == "check" and s.target == "cash_in_hand"
    kinds = [e["kind"] for e in s.ledger.entries]
    assert kinds.count("early_teachback") == 1 and "answered" not in kinds
    assert s.questions_asked == 0 and verify(s.ledger.entries, s.ledger.head)


@pytest.mark.parametrize("text", [
    "haath mein pachaas hazaar aayenge", "56940 kaise bana", "har hafte kitna dena hai",
    "haath mein 48410 aayenge, 1590 katega", "1590 katega, har hafte 1095 dena hai",
    "Kya haath mein 48410 aayenge aur har hafte 1095 dena hai?",
])
def test_one_or_two_facts_or_a_question_before_aage_is_not_a_teach_back(text):
    s = Session()
    s.start()
    s.hear("haan")
    assert not facts(s.hear(text))
    assert not s.first_answer
    assert not any(e["kind"] == "early_teachback" for e in s.ledger.entries)


@pytest.mark.parametrize("text, anchor", [
    ("haath mein 48410 aayenge aur har hafte 1095", "cash_in_hand"),
    ("har hafte 1095 dena hai, kul 56940", "total"),
])
def test_three_facts_with_a_cash_or_total_cue_are_enough_before_aage(text, anchor):
    s = Session()
    s.start()
    s.hear("haan")
    assert facts(s.hear(text)) == {anchor: "green", "instalment": "green", "frequency": "green"}
    assert s.state == "check"


def test_early_teachback_by_another_speaker_asks_for_her_own_explanation():
    from app import lines

    s = Session(lang="en")
    s.start()
    s.hear("yes")
    events = s.hear("She will get 48410 in her hand, 1095 every week and 56940 in total")
    assert s.state == "teachback" and not s.first_answer and not facts(events)
    assert says(events)[-1]["text"] == lines.teachback()["en"]


# ---- yes and no ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text,expected",
    [
        ("haan", True),
        ("haan ji", True),
        ("हाँ", True),
        ("yes, I agree", True),
        ("haan, main samajh gayi aur sahmat hoon", True),
        ("nahi", False),
        ("नहीं", False),
        ("nahi, kisi ne nahi maanga", False),
        ("haan, ek aadmi ne paise maange the", True),
        ("no", False),
        ("hmm", None),
        ("", None),
    ],
)
def test_yes_no(text, expected):
    assert yes_no(text) is expected


# ---- grading -------------------------------------------------------------------------------
def test_classic_miss_is_caught_in_her_words():
    v = grade("pachaas hazaar haath mein aayenge aur har mahine hazaar rupaye bharne hain", SAMPLE_LOAN)
    assert v["cash_in_hand"].status == "red"
    assert v["cash_in_hand"].said == 50000
    assert v["frequency"].status == "red"
    assert v["instalment"].status == "amber"


def test_correct_teachback_is_all_green():
    v = grade(
        "haath mein adtaalis hazaar chaar sau das aayenge, ek hazaar fee aur paanch sau nabbe bima katega, "
        "har hafte ek hazaar pachaanve bharna hai, kul chhappan hazaar nau sau chaalis wapas karna hai",
        SAMPLE_LOAN,
    )
    assert {f: x.status for f, x in v.items()} == {
        "cash_in_hand": "green",
        "deductions": "green",
        "instalment": "green",
        "frequency": "green",
        "total": "green",
    }


def test_bare_number_answers_the_question_asked():
    assert grade("48410", SAMPLE_LOAN, target="cash_in_hand")["cash_in_hand"].status == "green"
    assert grade("gyarah sau", SAMPLE_LOAN, target="instalment")["instalment"].status == "green"
    assert grade("pata nahi", SAMPLE_LOAN, target="total")["total"].status == "grey"


def test_one_deduction_only_is_amber():
    assert grade("ek hazaar fee katega", SAMPLE_LOAN)["deductions"].status == "amber"


def test_week_count_is_not_read_as_rupees():
    v = grade("har hafte 1095, 52 hafte tak", SAMPLE_LOAN)
    assert v["instalment"].status == "green"
    assert "cash_in_hand" not in v


# ---- the whole conversation ----------------------------------------------------------------
def test_happy_path_seals_a_verifiable_record():
    s = Session()
    ev = to_teachback(s)
    assert s.state == "teachback"
    ev = s.hear(
        "haath mein 48,410 aayenge, 1590 kat jaayega, har hafte 1095 dena hai, kul 56,940 wapas karna hai"
    )
    assert set(facts(ev).values()) == {"green"}
    assert s.state == "alone"
    s.hear("haan, akeli hoon")
    assert s.state == "private"
    s.hear("nahi")
    ev = s.hear("haan, main samajh gayi aur sahmat hoon")
    rec = next(e for e in ev if e["type"] == "record")["record"]
    assert rec["consent"] == "given"
    assert rec["understood_all"] is True
    assert rec["extra_money_reported"] is False
    assert verify(rec["entries"], rec["seal_sha256"])


def test_miss_is_repaired_then_rechecked_with_a_fresh_question():
    s = Session()
    to_teachback(s)
    ev = s.hear("pachaas hazaar haath mein aayenge")
    assert facts(ev)["cash_in_hand"] == "red"
    spoken = " ".join(e["en"] for e in says(ev))
    assert "You said 'pachaas hazaar'" in spoken
    assert "48,410" in spoken
    assert s.target == "cash_in_hand"
    ev = s.hear("adtaalis hazaar chaar sau das")
    assert facts(ev)["cash_in_hand"] == "green"
    assert s.target == "deductions"  # next unsaid fact is asked, not assumed


def test_two_failed_rounds_hand_over_to_a_human_and_never_block():
    s = Session()
    to_teachback(s)
    s.hear("pachaas hazaar haath mein")
    s.hear("pachaas hazaar")
    ev = s.hear("pachaas hazaar")
    assert facts(ev)["cash_in_hand"] == "unclear"
    assert any(e["type"] == "case" and e["case"] == "CALLBACK" for e in ev)


def test_extra_money_report_creates_a_hold_for_the_grievance_officer():
    s = Session()
    to_teachback(s)
    s.hear("haath mein 48410, 1590 kata, har hafte 1095, kul 56940")
    s.hear("haan")  # alone
    ev = s.hear("haan, agent ne paanch sau rupaye maange")
    assert any(e["type"] == "case" and e["case"] == "HOLD_REVIEW" for e in ev)
    assert s.extra_money_reported is True


def test_question_during_explanation_gets_a_fixed_answer():
    s = Session()
    s.start()
    s.hear("haan")
    ev = s.hear("bima kyun lagta hai?")
    assert "insurance" in says(ev)[0]["en"].lower()
    assert s.state == "explain"


def test_unknown_question_is_passed_to_the_lender_not_guessed():
    s = Session()
    s.start()
    s.hear("haan")
    s.hear("kya main jaldi poora loan chuka sakti hoon?")
    assert s.questions == ["kya main jaldi poora loan chuka sakti hoon?"]


def test_saying_no_at_the_start_ends_politely():
    s = Session()
    s.start()
    ev = s.hear("nahi")
    assert s.done and s.consent == "not_started"
    assert any(e["type"] == "record" for e in ev)


def test_english_mode_speaks_english():
    s = Session(lang="en")
    ev = s.start()
    assert says(ev)[0]["text"].startswith("Hello, I am Samjho")


def test_tampering_with_the_log_breaks_the_seal():
    s = Session()
    to_teachback(s)
    s.hear("haath mein 48410, 1590 kata, har hafte 1095, kul 56940")
    s.hear("nahi")
    rec = s.hear("haan")[-1]["record"]
    entries = copy.deepcopy(rec["entries"])
    assert verify(entries, rec["seal_sha256"])
    for e in entries:
        if e["kind"] == "verdict" and e["fact"] == "cash_in_hand":
            e["status"] = "red"
    assert not verify(entries, rec["seal_sha256"])


def test_aur_splits_clauses_so_each_number_gets_its_own_cue():
    v = grade("pachaas hazaar haath mein aayenge aur har mahine hazaar rupaye bharne hain", SAMPLE_LOAN)
    assert v["instalment"].said == 1000
    assert v["cash_in_hand"].said == 50000


def test_record_amounts_are_integers_so_a_browser_copy_still_verifies():
    import json

    s = Session()
    to_teachback(s)
    s.hear("haath mein 48410, 1590 kata, har hafte 1095, kul 56940")
    s.hear("nahi")
    rec = s.hear("haan")[-1]["record"]
    floats = [e["said"] for e in rec["entries"] if isinstance(e.get("said"), float)]
    assert floats == []
    # A browser re-serialises the JSON; simulate the round trip and check the seal still holds.
    entries = json.loads(json.dumps(rec["entries"]))
    assert verify(entries, rec["seal_sha256"])


def test_record_counts_first_answers_and_the_result_after_repair():
    s = Session()
    to_teachback(s)
    s.hear("pachaas hazaar haath mein aayenge, har mahine hazaar")  # cash red, freq red, instalment amber
    s.hear("adtaalis hazaar chaar sau das")  # cash repaired
    s.hear("pandrah sau nabbe")  # deductions, first answer, right
    s.hear("ek hazaar pachaanve")  # instalment repaired
    s.hear("agle hafte")  # frequency repaired
    s.hear("chhappan hazaar nau sau chaalis")  # total, first answer, right
    s.hear("nahi")
    rec = s.hear("haan")[-1]["record"]
    assert rec["right_first_answer"] == 2
    assert rec["right_after_samjho"] == 5
    assert rec["first_answer"]["cash_in_hand"] == "red"


def test_schedule_is_quoted_in_her_words_not_our_label():
    assert grade("har mahine hazaar", SAMPLE_LOAN)["frequency"].quote == "har mahine"
    assert grade("mahine nahi, har hafte", SAMPLE_LOAN)["frequency"].quote == "har hafte"


# ---- questions during the explanation (from Adwaith's first real-mic test, 28 Nov) ----------------
def _ask(text):
    s = Session()
    s.start()
    s.hear("haan")
    return s, says(s.hear(text))


@pytest.mark.parametrize(
    "question,expect_en",
    [
        ("एक और बार मुझे इसके बारे में समझा सकते हो क्या? थोड़े और आसान भाषा में।", "slowly once more"),
        ("ये मुझे कब तक चुकाना होगा?", "52 weeks"),
        ("किस्त के अलावा अब कुछ कहोगी मुझसे? इसके बारे में।", "Besides the instalment"),
        ("samajh nahi aaya", "slowly once more"),
        ("haath mein kitne milenge?", "Rs 48,410 reaches your hand"),
        ("bima kyun lagta hai?", "insurance"),
    ],
)
def test_real_questions_get_real_answers(question, expect_en):
    s, said = _ask(question)
    assert expect_en.lower() in said[0]["en"].lower()
    assert s.state == "explain"


def test_after_five_questions_samjho_moves_on_to_the_teachback():
    s = Session()
    s.start()
    s.hear("haan")
    for q in ["kab tak chukana hai?", "aur kya?", "bima kya hai?", "fees kya hai?"]:
        s.hear(q)
    assert s.state == "explain"  # three questions cut real askers off (friend 2, 30 Nov); five are allowed
    ev = s.hear("byaj kitna hai?")  # a repeat request would not count (30 Nov)
    assert s.state == "teachback"
    assert "move on" in " ".join(e["en"] for e in says(ev)).lower()


def test_generated_answers_may_only_use_the_loans_own_numbers():
    from app.answer import numbers_are_from_the_loan

    assert numbers_are_from_the_loan("हर हफ्ते 1095 रुपये, 52 हफ्ते तक", SAMPLE_LOAN)
    assert not numbers_are_from_the_loan("हर महीने 4,500 रुपये", SAMPLE_LOAN)
    assert not numbers_are_from_the_loan("The penalty is Rs 200", SAMPLE_LOAN)


def test_a_recorded_session_says_so_aloud_before_anything_else():
    first = says(Session(recording=True).start())[0]
    assert "recorded for a demo" in first["en"] and "रिकॉर्ड" in first["hi"]
    assert "recorded" not in says(Session().start())[0]["en"]


# ---- from the first real phone call (28 Nov, the builder testing on his own mobile) ----------
# Speech to text wrote these exact strings; each one exposed a grading bug.
def test_an_amount_cut_at_a_pause_is_read_as_one_amount():
    v = grade("1000. 95 रुपये।", SAMPLE_LOAN, "instalment")
    assert v["instalment"].status == "green" and v["instalment"].said == 1095
    assert grade("48,000. 410", SAMPLE_LOAN, "cash_in_hand")["cash_in_hand"].said == 48410


def test_a_comma_is_a_list_not_one_amount():
    v = grade("1000, 95 रुपये", SAMPLE_LOAN, None)
    assert all(x.said != 1095 for x in v.values())


def test_a_small_number_before_a_round_one_is_not_joined():
    v = grade("ठीक है तो. 13. 50,000 रुपये मिलेंगे।", SAMPLE_LOAN, None)
    assert v["cash_in_hand"].said == 50000


def test_one_number_answers_the_question_even_with_a_loose_word():
    # Asked for the total, he said "56,000 kisht": closer to the total than to an instalment.
    v = grade("56,000 किस्त।", SAMPLE_LOAN, "total")
    assert v["total"].said == 56000 and v["total"].status == "amber"  # 1.7% short: "almost" since 30 Nov tightening
    # But a number that fits the cued fact still goes there.
    assert grade("हर किस्त 1095", SAMPLE_LOAN, "total")["instalment"].status == "green"


def test_a_fact_handed_to_a_callback_is_not_graded_or_announced_again():
    s = Session()
    to_teachback(s)
    s.hear("pachaas hazaar haath mein")
    s.hear("pachaas hazaar")
    s.hear("pachaas hazaar")  # cash in hand now unclear, one CALLBACK
    ev = s.hear("pachaas hazaar haath mein aur kisht 900")
    assert facts(ev).get("cash_in_hand") != "red"
    assert not any(e["type"] == "case" and "cash" in e.get("detail", "") for e in ev)


# ---- from the second real phone call (28 Nov): a full session to the sealed record ------------
def test_the_loan_amount_said_first_does_not_block_her_cash_in_hand_answer():
    text = "हफ्ते। 50,000 रुपये में से। 1590. कम करने के बाद। बाकी 48410 रुपये हाथ में आएंगे। और उसके बाद 52 हफ्तों तक 1000।"
    v = grade(text, SAMPLE_LOAN, None)
    assert v["cash_in_hand"].status == "green" and v["cash_in_hand"].said == 48410
    assert v["deductions"].status == "green"


def test_a_cued_wrong_amount_still_counts_as_her_answer():
    # The classic miss must stay red: her own cue word, her own wrong number.
    assert grade("pachaas hazaar haath mein aayenge", SAMPLE_LOAN, None)["cash_in_hand"].status == "red"


def test_how_much_to_deposit_gets_the_fixed_instalment_answer():
    from app.answer import answer

    line, source = answer("हफ्ते। 52 हफ्तों तक कितने रुपये जमा करना है?", SAMPLE_LOAN)
    assert source == "fixed" and "1,095" in line["en"]


# ---- the seal covers the score, not only the log (found by running the video scripts) ---------
def _sealed_record():
    s = Session()
    to_teachback(s)
    s.hear("पचास हज़ार हाथ में आएँगे, हर महीने एक हज़ार पचानवे भरने हैं, कुल छप्पन हज़ार नौ सौ चालीस लौटाने हैं।")
    for answer in ("एक हज़ार", "पंद्रह सौ नब्बे", "अड़तालीस हज़ार चार सौ दस", "हर हफ्ते", "हर हफ्ते", "नहीं", "हाँ, मैं समझ गई और सहमत हूँ"):
        if s.state == "done":
            break
        ev = s.hear(answer)
    return next(e["record"] for e in ev if e["type"] == "record")


def test_an_untouched_record_verifies_after_a_json_round_trip():
    import json

    from app.record import verify_record

    rec = json.loads(json.dumps(_sealed_record(), ensure_ascii=False))
    assert verify_record(rec)


def test_a_record_sealed_on_a_whole_second_survives_a_browser_round_trip(monkeypatch):
    import json
    from types import SimpleNamespace

    from app.record import verify_record

    monkeypatch.setattr("app.record.time", SimpleNamespace(time=lambda: 1765600000.0004))
    record = _sealed_record()
    assert verify_record(record)

    # JSON.stringify drops the trailing .0 on whole numbers.
    def browser_number(token):
        value = float(token)
        return int(value) if value.is_integer() else value

    downloaded = json.loads(json.dumps(record), parse_float=browser_number)
    assert verify_record(downloaded)
    downloaded["entries"][0]["t"] += 0.001
    assert not verify_record(downloaded)


@pytest.mark.parametrize(
    "edit",
    [
        lambda r: r.__setitem__("right_first_answer", 5),
        lambda r: r["facts"]["cash_in_hand"].__setitem__("said", 48411),
        lambda r: r.__setitem__("consent", "declined"),
        lambda r: r.__setitem__("extra_money_reported", True),
    ],
)
def test_changing_the_score_or_a_fact_on_top_breaks_the_seal(edit):
    from app.record import verify_record

    rec = copy.deepcopy(_sealed_record())
    edit(rec)
    assert not verify_record(rec)


def test_a_record_without_a_sealed_summary_does_not_verify():
    from app.record import verify_record

    rec = _sealed_record()
    rec["entries"] = [e for e in rec["entries"] if e["kind"] != "summary"]
    assert not verify_record(rec)


@pytest.mark.parametrize("text", ["ना", "ना।", "ना जी, किसी ने नहीं माँगा"])
def test_na_on_its_own_is_no(text):
    assert yes_no(text) is False


def test_na_inside_a_word_is_not_no():
    assert yes_no("नाम बताइए") is None


# ---- natural answers to "if you pay this Monday, when is the next one due?" -------------------
@pytest.mark.parametrize(
    "text,expected",
    [("अगले सोमवार", "green"), ("agle somvaar ko", "green"), ("next Monday", "green"), ("सात दिन बाद", "green"),
     ("अगले महीने", "red"), ("next month", "red")],
)
def test_a_day_answers_the_schedule_question(text, expected):
    assert grade(text, SAMPLE_LOAN, "frequency")["frequency"].status == expected


def test_a_day_alone_is_not_a_schedule_when_nobody_asked():
    assert "frequency" not in {k for k, v in grade("अगले सोमवार", SAMPLE_LOAN, None).items() if v.status != "grey"}


def test_clean_goodbye_never_promises_to_send_questions():
    s = Session()
    to_teachback(s)
    s.hear("adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees")
    s.hear("हाँ, अकेली हूँ")
    s.hear("नहीं")
    ev = s.hear("हाँ, मैं समझ गई और सहमत हूँ")
    bye = " ".join(e["en"] for e in says(ev))
    assert "sealed" in bye and "questions will reach" not in bye


def test_insurance_cover_is_described_only_when_the_loan_states_it():
    import dataclasses

    from app.answer import fixed_answer

    stated = fixed_answer("बीमा क्या है?", SAMPLE_LOAN)
    assert "pays off the rest of the loan" in stated["en"] and "590" in stated["en"]
    bare = fixed_answer("बीमा क्या है?", dataclasses.replace(SAMPLE_LOAN, insurance_cover=None))
    assert "pays off" not in bare["en"] and "Ask the lender what it covers" in bare["en"] and "590" in bare["en"]


# ---- a confused question is never a no (friend's test call, 29 Nov) ---------------------------
@pytest.mark.parametrize(
    "text,expected",
    [
        ("मैंने कुछ नहीं बोला, आप बोलो क्या बोल रहे थे।", None),
        ("क्या? कौन बोल रहा है?", None),
        ("main kuch nahi samjha ki aap kaun ho aur kyon call kiya", None),
        ("नहीं", False),
        ("नहीं, अभी नहीं", False),
        ("abhi nahi", False),
        ("हाँ", True),
        ("हाँ, मैं समझ गई और सहमत हूँ", True),
    ],
)
def test_consent_reads_only_a_real_yes_or_no(text, expected):
    from app.flow import consent_answer

    assert consent_answer(text) is expected


def test_a_confused_reply_at_the_start_asks_again_instead_of_hanging_up():
    s = Session()
    s.start()
    ev = s.hear("मैंने कुछ नहीं बोला, आप बोलो क्या बोल रहे थे।")
    assert s.state == "consent"
    assert any("Shall we start" in e["en"] for e in says(ev))
    s.hear("हाँ")
    assert s.state == "explain"


# ---- the builder's own test call, 29 Nov: "50,000 mein se ... kam karne ke baad 48,410" -------
def test_the_amount_things_are_taken_out_of_is_not_her_answer():
    t = ("ठीक है, मैं बताता हूँ। तो loan का amount 50,000 में से 1000. 90, एक sorry, 1000. ₹590. "
         "कम करने के बाद 48,000. 410 रुपये होंगे। और उसमें से और उसके बाद 52 हफ्तों तक। हर हफ्ते 1000.")
    v = grade(t, SAMPLE_LOAN, None)
    assert v["cash_in_hand"].status == "green" and v["cash_in_hand"].said == 48410
    assert v.get("deductions") is None or v["deductions"].status != "green"  # a self-correction is not a pass


@pytest.mark.parametrize(
    "text,fact,status",
    [
        ("pachaas hazaar mein se kat ke baaki adtaalis hazaar chaar sau das", "cash_in_hand", "green"),
        ("पंद्रह सौ नब्बे कम हो जाएँगे", "deductions", "green"),
        ("50,000 में से 48,410 बचेंगे", "cash_in_hand", "green"),
    ],
)
def test_everyday_words_for_after_and_reduced(text, fact, status):
    assert grade(text, SAMPLE_LOAN, None)[fact].status == status


# ---- "say the numbers in English" (friend's test call, 29 Nov) ----------------------------------
def test_asking_for_english_numbers_re_explains_with_english_amounts():
    s = Session()
    to_teachback(s)
    ev = s.hear("आप ये एक काम करिए ये जो आपने बहुत सारे नंबर बताए हैं उसको English में बताइए क्योंकि मेरे को हिंदी में नंबर नहीं आते।")
    spoken = " ".join(e["text"] for e in says(ev))
    assert "forty-eight thousand four hundred ten rupees" in spoken
    assert "one thousand ninety-five rupees" in spoken
    assert "अड़तालीस हज़ार" not in spoken  # no Hindi number words left in what is spoken
    assert s.state == "teachback"  # nothing was graded; the question is asked again
    assert not any(e["type"] == "fact" for e in ev)
    # Her answer in English numbers still grades.
    ev = s.hear("forty eight thousand four hundred ten haath mein, har hafte ten ninety five, total fifty six thousand nine hundred forty")
    assert facts(ev)["cash_in_hand"] == "green"


def test_later_lines_keep_english_amounts_and_the_screen_keeps_both():
    s = Session()
    to_teachback(s)
    s.hear("please numbers in english")
    ev = s.hear("pachaas hazaar haath mein aayenge")
    repair = " ".join(e["text"] for e in says(ev))
    assert "forty-eight thousand four hundred ten rupees" in repair
    assert any("अड़तालीस" in e["hi"] for e in says(ev))  # the Hindi transcript line is unchanged


@pytest.mark.parametrize("n,words", [(48410, "forty-eight thousand four hundred ten"), (1095, "one thousand ninety-five"),
                                     (56940, "fifty-six thousand nine hundred forty"), (52, "fifty-two"), (150000, "one lakh fifty thousand")])
def test_english_words(n, words):
    from app.numwords import english_words

    assert english_words(n) == words


# ---- "I do not agree" is never consent (friend's test call, 29 Nov: it was sealed as consent) ----
@pytest.mark.parametrize(
    "text",
    [
        "मैं सहमत नहीं हूँ। यह बहुत बड़ा scam लग रहा है मेरे को। यह बहुत unfair है।",
        "मैं सहमत नहीं हूँ",
        "main sahmat nahi hoon",
        "I don't agree",
        "I do not agree with this",
        "theek nahi laga mujhe",
        "नहीं, मैं सहमत नहीं",
        "नहीं हूँ सहमत",
    ],
)
def test_a_negated_agree_is_a_no(text):
    from app.flow import consent_answer

    assert yes_no(text) is False
    assert consent_answer(text) is not True


def test_his_refusal_is_recorded_as_declined():
    s = Session()
    to_teachback(s)
    s.hear("adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees")
    s.hear("नहीं")
    ev = s.hear("मैं सहमत नहीं हूँ। यह बहुत बड़ा scam लग रहा है मेरे को। यह बहुत unfair है।")
    rec = next(e["record"] for e in ev if e["type"] == "record")
    assert rec["consent"] != "given"


@pytest.mark.parametrize("text", ["हाँ, मैं समझ गई और सहमत हूँ", "haan, main sahmat hoon", "हाँ बिल्कुल", "yes I agree"])
def test_a_real_yes_is_still_yes(text):
    assert yes_no(text) is True


# ---- polite "na" is "please", not "no" (friend 2's call, 29 Nov: the session ended before it began) --
@pytest.mark.parametrize(
    "text",
    [
        "हाँ, शुरू कीजिए ना। आपका. आपका तो sound सुनने में बहुत अच्छा लगता है।",
        "शुरू कीजिए ना",
        "haan bataiye na",
        "chalo na shuru karo",
        "हाँ बताइए ना",
    ],
)
def test_polite_na_is_a_yes(text):
    from app.flow import consent_answer

    assert consent_answer(text) is True


def test_friend_two_hears_the_explanation():
    s = Session()
    s.start()
    s.hear("हाँ, शुरू कीजिए ना। आपका. आपका तो sound सुनने में बहुत अच्छा लगता है।")
    assert s.state == "explain"


@pytest.mark.parametrize("text", ["ना", "ना।", "नहीं", "na", "abhi nahi"])
def test_a_plain_na_is_still_no(text):
    assert yes_no(text) is False


# ---- her real questions get real answers (friend 2's call, 29 Nov) ----------------------------
@pytest.mark.parametrize(
    "question,expect",
    [
        ("ये मैं ये नहीं लौटाया तो आप क्या करेंगे?", "late charge"),
        ("आप यह loan में नहीं दिया तो यह मेरे हाथ से खींचने के लिए। गुंडा बेचेंगे या कोई और को बेचेंगे?", "threaten"),
        ("ये सिर्फ. पर interest है compound interest. Sorry मुझको ये के हिंदी नहीं मालूम।", "yearly cost"),
        ("recovery agent ghar aayega kya", "threaten"),
    ],
)
def test_her_real_questions_get_fixed_answers(question, expect):
    from app.answer import fixed_answer

    a = fixed_answer(question, SAMPLE_LOAN)
    assert a is not None and expect in a["en"]


def test_a_question_during_the_check_is_answered_then_the_question_is_asked_again():
    s = Session()
    to_teachback(s)
    s.hear("pachaas hazaar haath mein aayenge")  # cash in hand red, Samjho asks again
    target = s.target
    ev = s.hear("नहीं नहीं नहीं। मैं मेरे को बात करने दो, ये बीमा क्या होता है? बीमा कितना है?")
    spoken = " ".join(e["en"] for e in says(ev))
    assert "insurance" in spoken.lower() and "590" in spoken
    assert s.target == target and s.state == "check"
    assert not any(e["type"] == "fact" for e in ev)  # nothing graded from a question


@pytest.mark.parametrize(
    "text",
    [
        "हाँ। [name], मुझे ये number कुछ समझ में नहीं आ रहा है। ये क्या number है? मैंने ये number कुछ नहीं सीखा",
        "mujhe ye numbers samajh nahi aa rahe",
        "मेरे को हिंदी में नंबर नहीं आते",
    ],
)
def test_saying_the_numbers_make_no_sense_switches_them_to_english(text):
    s = Session()
    to_teachback(s)
    s.hear("pachaas hazaar haath mein aayenge")
    ev = s.hear(text)
    assert s.numbers_in_english
    assert "forty-eight thousand four hundred ten rupees" in " ".join(e["text"] for e in says(ev))


def test_not_understanding_something_else_does_not_switch():
    s = Session()
    to_teachback(s)
    s.hear("bima samajh nahi aaya")
    assert not s.numbers_in_english


# ---- after the teach-back, respond to what she actually says (friend 2's call, 29 Nov) ------
def test_asking_to_stop_ends_kindly_with_a_callback():
    from app.record import verify_record

    s = Session()
    to_teachback(s)
    ev = s.hear("अरे आपको तो कुछ मालूम है? आप बोल रहे हैं कि लेंडर बोलेगा तो आप क्यों मुझे call किया? मेरे समय बर्बाद करने "
                "के लिए आया है आप? अब जाइए। मैं अब वो लेंडर आदमी के साथ बात करूँगा, आप जाइए।")
    assert s.state == "done"
    assert any(e["type"] == "case" and e["case"] == "CALLBACK" for e in ev)
    rec = next(e["record"] for e in ev if e["type"] == "record")
    assert rec["consent"] == "stopped" and verify_record(rec)


@pytest.mark.parametrize("text,expect", [("1. आप यह बोलिए 1590। क्या होता है?", "fee"), ("48410 kya hai", "reaches your hand"),
                                         ("56,940 matlab?", "total you repay")])
def test_what_is_this_amount(text, expect):
    from app.answer import fixed_answer

    a = fixed_answer(text, SAMPLE_LOAN)
    assert a is not None and expect in a["en"]


def test_nothing_right_does_not_start_with_the_rest():
    from app import lines

    assert not lines.praise(0, 5)["hi"].startswith("बाकी")


@pytest.mark.parametrize("text", ["मुझे बात करने दो", "रुकिए एक मिनट", "aage jaiye"])
def test_these_do_not_stop_the_session(text):
    s = Session()
    to_teachback(s)
    s.hear(text)
    assert s.state != "done"


@pytest.mark.parametrize("text", ["अह क्या वापस? दोहरा सकते हैं।", "पूरा repeat कीजिए जो पहले बोल रहे थे ना उसको वापस बोलिए।", "can you repeat that"])
def test_repeat_requests_get_the_fixed_slow_explanation(text):
    from app.answer import fixed_answer

    a = fixed_answer(text, SAMPLE_LOAN)
    assert a is not None and "48,410" in a["en"]


# ---- second round, friend 1 (30 Nov) ------------------------------------------------------------
def test_asking_to_hear_it_again_does_not_use_up_questions():
    s = Session()
    s.start()
    s.hear("हाँ")
    for t in ["अह क्या वापस? दोहरा सकते हैं।", "पूरा repeat कीजिए जो पहले बोल रहे थे ना उसको वापस बोलिए।"]:
        s.hear(t)
    assert s.state == "explain" and s.questions_asked == 0  # two repeats, still in the explanation


def test_a_third_say_it_again_goes_fact_by_fact_instead_of_the_same_paragraph():
    s = Session()
    s.start()
    s.hear("हाँ")
    for t in ["दोहरा सकते हैं", "पूरा repeat कीजिए", "phir se bataiye"]:
        out = says(s.hear(t))
    assert "one thing at a time" in out[0]["en"] and s.state == "check"
    assert out[-1]["en"] == "How much money will reach your hand?"  # a small question, not the long paragraph


@pytest.mark.parametrize(
    "text",
    [
        "ये थोड़ा ज़्यादा नहीं है। आप है ना एक असली इंसान को भेजिए मेरे पास जिसके मैं एक अच्छे से बात कर पाऊं ना कि एक robot",
        "मैं बोल रहा हूँ कि आप एक इंसान को लाइए जिसपे मैं बात कर पाऊँ",
        "अरे आप ना जाइए, मेरे को स्वीकार नहीं है, ठीक है?",
        "I want to talk to a real person",
    ],
)
def test_asking_for_a_person_or_to_go_away_books_a_callback(text):
    s = Session()
    to_teachback(s)
    ev = s.hear(text)
    assert s.state == "done" and any(e["type"] == "case" and e["case"] == "CALLBACK" for e in ev)


def test_swikar_nahi_is_a_no():
    from app.flow import consent_answer

    assert consent_answer("मेरे को स्वीकार नहीं है") is False


def test_reporting_a_threat_or_promise_opens_a_grievance_case():
    s = Session()
    to_teachback(s)
    s.hear("adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees")
    s.hear("हाँ")  # alone
    ev = s.hear("मेरे को धमकाया जा रहा था और मेरे को वादा किया कि मेरे को एक PlayStation 5 दिया जाएगा loan के बदले।")
    assert any(e["type"] == "case" and e["case"] == "HOLD_REVIEW" for e in ev)
    assert s.state == "final_consent"


def test_saying_no_one_threatened_me_is_still_no():
    s = Session()
    to_teachback(s)
    s.hear("adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees")
    s.hear("हाँ")  # alone
    ev = s.hear("नहीं, किसी ने धमकाया नहीं")
    assert not any(e["type"] == "case" and e["case"] == "HOLD_REVIEW" for e in ev)


@pytest.mark.parametrize("text", ["मेरे को ना ये loan के terms स्वीकार नहीं है। आप यहां से निकलिए और मेरे को परेशान ना कीजिए",
                                  "फोन काटिए भाई। क्या हाल चल रहा है?", "please hang up"])
def test_hang_up_and_stop_bothering_me_end_the_call(text):
    s = Session()
    to_teachback(s)
    s.hear(text)
    assert s.state == "done"


# ---- English self-test call on the builder's own phone (30 Nov) ---------------------------------
# Speech to text wrote these exact strings.
_EN_TEACHBACK = (
    "From the 50000 loan after deductions. Of 1590. I will be getting. 48. thousand four hundred and ten and after "
    "that for fifty two weeks per week I have to pay one thousand ninety five rupees. Am I right?"
)


def test_a_digit_cut_off_its_thousand_is_one_amount_not_a_second_deduction():
    v = grade(_EN_TEACHBACK, SAMPLE_LOAN, None)
    assert v["cash_in_hand"].status == "green" and v["cash_in_hand"].said == 48410
    assert v["deductions"].status == "green" and v["deductions"].said == 1590  # was red: "1590 + 1,410"
    assert v["instalment"].status == "green" and v["frequency"].status == "green"


def test_a_digit_is_joined_to_a_thousand_only_across_a_pause():
    v = grade("48, thousand four hundred and ten", SAMPLE_LOAN, None)  # a comma is a list
    assert all(x.said != 48410 for x in v.values())
    v = grade("1500. thousand four hundred", SAMPLE_LOAN, None)  # 1500 cannot be the head of a thousand
    assert all(x.said != 1501400 for x in v.values())


@pytest.mark.parametrize(
    "text",
    [
        "Could you elaborate once more regarding all the rules and regulations for this loan?",
        "Metrics needed for this loan, could you tell me that once again?",
        "please explain one more time",
    ],
)
def test_english_ways_of_asking_to_hear_it_again(text):
    from app.answer import fixed_answer, is_repeat_request

    assert is_repeat_request(text)
    a = fixed_answer(text, SAMPLE_LOAN)
    assert a is not None and "48,410" in a["en"]


def test_a_nudge_asks_for_what_the_step_needs_and_is_in_the_record():
    s = Session(lang="en")
    s.start()
    assert "yes or no" in says(s.nudge())[0]["en"]
    s.hear("yes")
    assert "next" in says(s.nudge())[0]["en"]
    assert s.state == "explain"  # a nudge never moves the conversation on
    assert [e["state"] for e in s.ledger.entries if e["kind"] == "nudged"] == ["consent", "explain"]
    sealed = Session()
    sealed.state = "done"
    assert sealed.nudge() == []


# ---- Hindi retest on the new build (30 Nov) ------------------------------------------------------
_HI_RETEST = (
    "ठीक है, मैं बताता हूँ। 50,000 के loan में से 1,590 रुपये 20 और बाकी इसके कटने के बाद। बाकी हज़ार में। "
    "48,410 रुपये आएंगे। और हर हर हफ्ते. 1 साल यानी कि. 52. हफ्तों के लिए। मुझे. कितना देना है? "
    "मुझे लगता है कि 1095 रुपये। हर हफ्ते देना है। सही है ना?"
)


def test_a_bare_thousand_gives_way_to_the_amount_she_says_next():
    v = grade(_HI_RETEST, SAMPLE_LOAN, None)
    assert v["cash_in_hand"].status == "green" and v["cash_in_hand"].said == 48410  # was "हज़ार", 1,000
    assert v["deductions"].status == "green" and v["instalment"].status == "green"


def test_a_bare_thousand_alone_is_still_heard():
    v = grade("हाथ में हज़ार आएंगे", SAMPLE_LOAN, None)
    assert v["cash_in_hand"].said == 1000 and v["cash_in_hand"].status == "red"


def to_final_consent(s: Session) -> None:
    to_teachback(s)
    s.hear("adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees")
    s.hear("हाँ, अकेली हूँ")
    s.hear("नहीं")
    assert s.state == "final_consent"


@pytest.mark.parametrize(
    "text, expect",
    [
        ("हाँ मैं समझ गई और सहमत हूँ लेकिन एक और बार इसके बारे में बताओगे?", "48,410"),
        ("नहीं, मैं पूछ रहा था। इससे ज़्यादा अच्छा कोई loan होगा क्या?", "ask for time"),
    ],
)
def test_a_question_at_consent_is_answered_and_consent_asked_again(text, expect):
    s = Session()
    to_final_consent(s)
    lines_said = says(s.hear(text))
    assert expect in lines_said[0]["en"]
    assert "do you want this loan" in lines_said[-1]["en"]
    assert s.state == "final_consent" and s.consent is None  # never sealed while she is still asking


def test_an_unknown_question_at_consent_goes_to_the_lender_and_consent_is_asked_again(monkeypatch):
    from app import flow

    monkeypatch.setattr(flow, "answer", lambda text, loan: (None, "none"))
    s = Session()
    to_final_consent(s)
    lines_said = says(s.hear("loan officer ka naam kya hai?"))
    assert "noted your question" in lines_said[0]["en"] and "do you want this loan" in lines_said[-1]["en"]
    assert s.questions == ["loan officer ka naam kya hai?"]
    s.hear("हाँ, मैं समझ गई और सहमत हूँ")
    assert s.consent == "given" and s.state == "done"


# ---- friend 2, English, on the phone (30 Nov) -----------------------------------------------------
_FRIEND2_TEACHBACK = (
    "Okay, so I will be taking a loan of fifty thousand and from that there will be deduction of one thousand five "
    "hundred and ninety. And so I will be getting 48410. In hand. And after that for 52 weeks I'll have to pay ₹1095 "
    "every week to make sure that I pay back a total of 56940."
)


def test_naming_the_loan_in_english_is_not_her_cash_in_hand():
    v = grade(_FRIEND2_TEACHBACK, SAMPLE_LOAN, None)
    assert all(x.status == "green" for x in v.values()) and len(v) == 5  # was 4 of 5: "fifty thousand" as cash
    assert v["cash_in_hand"].said == 48410


def test_fifty_thousand_in_hand_is_still_wrong():
    assert grade("mera loan 50,000 ka hai, haath mein 50,000 aayenge", SAMPLE_LOAN, None)["cash_in_hand"].status == "red"
    assert grade("I will get fifty thousand in hand", SAMPLE_LOAN, None)["cash_in_hand"].status == "red"


@pytest.mark.parametrize(
    "text",
    [
        "How did the How did the calculation of 56940 come?",
        (
            "That's what I'm asking you. How did the additional six thousand nine hundred and forty come? Like, is it the "
            "interest rate or what is it? And what is the percentage? Please tell me about that."
        ),
        "56,940 kaise bana?",
    ],
)
def test_how_the_total_is_made_gets_the_sum_and_the_interest(text):
    from app.answer import fixed_answer

    a = fixed_answer(text, SAMPLE_LOAN)
    assert "52 weekly instalments of Rs 1,095" in a["en"] and "32.8 percent" in a["en"]


def test_how_much_do_i_get_is_still_the_cash_in_hand():
    from app.answer import fixed_answer

    assert "48,410 reaches your hand" in fixed_answer("how much do I get in hand?", SAMPLE_LOAN)["en"]


# ---- warmth and listening, from friend 1's whole call (29 Nov) and his feedback -------------------
def to_check(s: Session, teachback: str = "हाथ में 48,410 आएँगे") -> list[dict]:
    to_teachback(s)
    return s.hear(teachback)


def test_a_right_answer_in_the_check_is_praised_and_the_praise_varies():
    s = Session(lang="en")
    to_check(s)
    first = says(s.hear("1590"))
    second = says(s.hear("1095"))
    assert first[0]["en"] == "Yes, exactly right!" and second[0]["en"] == "Very good!"


def test_one_right_at_the_teach_back_is_singular_and_warm():
    s = Session()
    out = says(to_check(s))
    assert out[0]["hi"].startswith("अच्छा! कुछ बातें आपने सही समझीं।")  # warm, and no score read aloud


def test_say_it_again_at_the_teach_back_repeats_and_gives_her_turn_back():
    s = Session()
    to_teachback(s)
    out = says(s.hear("repeat करने बोला, ये क्या चल रहा है?"))
    assert "48,410" in out[0]["en"] and "Now your turn" in out[-1]["en"]
    assert s.state == "teachback" and s.first_answer == {}  # not graded as a wrong answer


def test_teach_back_help_is_limited_then_it_moves_on():
    s = Session()
    to_teachback(s)
    for _ in range(3):
        s.hear("phir se bataiye")
    assert s.state == "check"


def test_i_cannot_count_gets_kindness_not_the_same_line_again():
    s = Session(lang="en")
    to_check(s)
    s.hear("1590")
    s.hear("1095")
    s.hear("weekly")
    s.hear("65,690")  # the total, wrong
    out = says(s.hear("आप बताइए मेरे से गिनती नहीं होती। बहुत मुश्किल है।"))
    assert out[0]["en"].startswith("That is all right, it does feel hard")
    assert "56,940" in out[0]["en"]


def test_close_but_not_exact_is_almost_and_a_second_try_is_once_more():
    s = Session(lang="en")
    to_check(s)
    s.hear("1590")
    out = says(s.hear("1000. 1000."))  # the instalment: close, not exact
    assert out[0]["en"].startswith("Almost! ")
    out = says(s.hear("pata nahi kitna"))
    assert out[0]["en"].startswith("That is all right")


def test_a_promised_gift_is_answered_and_a_threat_is_called_wrong():
    s = Session(lang="en")
    to_check(s, "adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees")
    assert s.state == "alone"
    s.hear("yes, I am alone")
    assert s.state == "private"
    out = " ".join(x["en"] for x in says(s.hear(
        "मेरे को धमकाया जा रहा था और मेरे को वादा किया कि मेरे को एक PlayStation 5 दिया जाएगा loan के बदले। क्या मेरे को मिलेगा? हाँ या ना?"
    )))
    assert "Nobody has the right to threaten you" in out and "no gift or prize comes with this loan" in out


def test_an_upset_question_at_consent_is_heard_answered_and_asked_again():
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear(
        "क्या आप इससे अच्छा loan मेरे को नहीं दे सकते? यह बहुत गंदा loan है। आपने जो समझाया वो मेरे को एक तो समझ नहीं आया।"
    ))
    assert out[0]["en"].startswith("I hear you, and you are right to ask.") and "do you want this loan" in out[-1]["en"]
    assert "ask for time" in out[0]["en"]  # the better-loan question he asked, not only the explanation again
    assert s.consent is None


def test_a_question_during_the_explanation_is_welcomed():
    s = Session(lang="en")
    s.start()
    s.hear("yes")
    out = says(s.hear("How much amount would I pay in total?"))
    assert out[0]["en"].startswith("Good question. You repay Rs 56,940")


@pytest.mark.parametrize(
    "text",
    ["तेरे को थोड़ा इसका वो किस्त plan जो भी है उसे बढ़ाना पड़ेगा", "kya kisht thodi kam kar sakte hain?", "can I get a longer plan?"],
)
def test_a_longer_plan_or_smaller_instalment_is_answered(text):
    from app.answer import fixed_answer

    assert "more weeks means a smaller instalment" in fixed_answer(text, SAMPLE_LOAN)["en"]


def test_go_on_is_not_a_request_for_a_longer_plan():
    from app.answer import fixed_answer

    a = fixed_answer("चलो आगे बढ़िए", SAMPLE_LOAN)
    assert a is None or "more weeks" not in a["en"]


# ---- consent fails closed (borrower simulator and code audit, 30 Nov) ----------------------------------
# Every string below is one the simulator or the audit fed through the real Session.
def _cases(s):
    return [c for c in s.ledger.entries if c["kind"] == "case"]


@pytest.mark.parametrize(
    "text",
    ["हाँ ठीक है लेकिन मेरे पति से पूछना पड़ेगा", "Okay, let me think about it and talk to my husband first",
     "theek hai, main apne pati se pooch ke bataungi", "मुझे सोचने का टाइम चाहिए",
     "परिवार से पूछना है", "family se puchna hai", "I need some time", "later", "not now",
     "हाँ ठीक है, फैमिली से पूछना है", "thoda time dijiye", "ok, I will check with my wife and tell you",
     "हाँ, जब पति मान जाएँगे तब", "बाद में", "baad mein", "mujhe thoda waqt chahiye", "मैं सोचूँगी"],
)
def test_wanting_time_or_family_is_recorded_as_deferred_never_as_consent(text):
    s = Session(lang="en")
    to_final_consent(s)
    s.hear(text)
    assert s.consent == "deferred" and s.state == "done"
    assert any(c["case"] == "CALLBACK" for c in _cases(s))


@pytest.mark.parametrize("text", [
    "haan, pehle biwi se baat karni hai", "Yes, later", "हाँ जी, बाद में", "okay, I need more time",
    "haan, jab pati maan jayenge tab", "जी, थोड़ा समय दीजिए", "haan, abhi nahi",
    "ok, I'll decide later", "haan baad me", "Yes, not right now",
])
def test_a_polite_yes_before_asking_for_time_is_deferred(text):
    s = Session()
    to_final_consent(s)
    s.hear(text)
    assert s.done and s.consent == "deferred"
    assert [c["case"] for c in _cases(s)] == ["CALLBACK"]


@pytest.mark.parametrize("text, expected", [
    ("I can't agree to this", "declined"), ("I cannot accept", "declined"),
    ("I won’t agree", "declined"), ("I am not okay with this", "declined"),
    ("sahmat hona mushkil hai", None), ("सहमत होना मुश्किल है", None),
    ("हाँ एक मिनट", None), ("ji boliye", None), ("haan, ek minute", None),
    ("yes, go on", None), ("हेलो, हाँ हाँ बोलो", None), ("haan sun rahi hoon", None),
    ("yes, I'm listening", None), ("yes, just a minute", None), ("I can't say yes", "declined"),
])
def test_a_refusal_or_a_listening_noise_with_a_yes_word_is_never_sealed(text, expected):
    s = Session()
    to_final_consent(s)
    events = s.hear(text)
    assert s.consent == expected
    if expected is None:
        assert s.state == "final_consent" and says(events)
        assert not any(e["type"] == "record" for e in events)
    else:
        assert s.done


def test_listening_noises_at_consent_are_bounded_and_allow_a_fresh_answer():
    s = Session()
    to_final_consent(s)
    s.hear("ji boliye")
    assert s.consent is None
    s.hear("haan, main sahmat hoon")
    assert s.consent == "given"
    s = Session()
    to_final_consent(s)
    for text in ("जी बोलिए", "haan ek minute", "hello, yes"):
        s.hear(text)
    assert s.done and s.consent == "not_given"
    assert [c["case"] for c in _cases(s)] == ["CALLBACK"]


@pytest.mark.parametrize("text", [
    "I agree now, my first payment is a week later", "haan, main pehle se sahmat hoon",
    "हाँ, मैं सहमत हूँ। किस्त बाद में भरूँगी", "haan, main sahmat hoon, baad mein kisht bharungi",
    "Hello, I agree to the loan", "yes, I accept these terms", "ji boliye, main sahmat hoon",
])
def test_incidental_timing_or_a_greeting_preserves_an_explicit_agreement(text):
    s = Session()
    to_final_consent(s)
    s.hear(text)
    assert s.consent == "given"


@pytest.mark.parametrize("text", ["Can I pay later?", "पहले कितनी किस्त देनी है?", "Who should I check with?"])
def test_a_question_about_timing_at_consent_is_not_a_deferral(text):
    s = Session(lang="en")
    to_final_consent(s)
    s.hear(text)
    assert s.state == "final_consent" and s.consent is None
    assert not _cases(s)


@pytest.mark.parametrize("text", [
    "officer sahab bol rahe hain haan kar do, to haan", "my husband is telling me to say yes, so yes",
    "अफसर बोल रहे हैं हाँ कर दो", "she says I should say yes",
])
def test_a_yes_someone_told_her_to_say_is_not_sealed_in_other_words(text):
    s = Session()
    to_final_consent(s)
    first = says(s.hear(text))
    assert s.state == "final_consent" and s.consent is None
    assert "This decision is yours alone" in first[0]["en"]
    s.hear(text)
    assert s.done and s.consent == "not_given"
    assert [c["case"] for c in _cases(s)] == ["CALLBACK"]


def test_agreeing_while_saying_she_cannot_pay_is_held_for_an_affordability_review():
    s = Session(lang="en")
    to_final_consent(s)
    s.hear("सहमत हूँ लेकिन ये किस्त बहुत ज़्यादा है, मैं भर नहीं पाऊँगी")
    assert s.consent == "deferred"
    assert any(c["case"] == "AFFORDABILITY_REVIEW" for c in _cases(s))


def test_a_coached_yes_asks_for_her_own_words_then_is_not_sealed():
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear("हाँ बोल दो madam, जल्दी करो"))
    assert "This decision is yours alone" in out[0]["en"] and s.consent is None
    s.hear("मेरे पति कह रहे हैं हाँ बोल दो, तो हाँ")
    assert s.consent == "not_given" and any(c["case"] == "CALLBACK" for c in _cases(s))


@pytest.mark.parametrize("text", ["चलो छोड़ो जाने दो। सहमत हूँ मैं इससे।",
                                  "Yeah sure whatever, just finish it, I'm tired"])
def test_a_tired_yes_hears_that_no_is_fine_and_is_asked_once_more(text):
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear(text))
    assert "Saying no is completely fine" in out[0]["en"] and s.consent is None
    s.hear("हाँ, मैं समझ गई और सहमत हूँ")
    assert s.consent == "given"  # a clear, free yes the second time is sealed


def test_an_explicit_statement_of_compulsion_cannot_be_cleared_by_repeating_yes():
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear("आप लोग लूटते हो, पर मजबूरी है, हाँ"))
    assert "No agreement" in out[0]["en"] and s.consent is None
    s.hear("हाँ, मैं समझ गई और सहमत हूँ")
    assert s.consent == "not_given" and any(c["case"] == "CALLBACK" for c in _cases(s))


def test_the_same_reluctant_yes_twice_is_not_sealed():
    s = Session(lang="en")
    to_final_consent(s)
    s.hear("चलो छोड़ो, सहमत हूँ")
    s.hear("हाँ सहमत हूँ, पर मजबूरी है")
    assert s.consent == "not_given"


@pytest.mark.parametrize(
    "text",
    ["ji nahi, mujhe yeh loan nahi chahiye", "जी नहीं, अभी नहीं", "Yes I understood everything, but I don't want this loan",
     "haan maine sab samajh liya, par mujhe ye loan nahi lena"],
)
def test_a_refusal_wins_over_any_yes_before_it(text):
    s = Session(lang="en")
    to_final_consent(s)
    s.hear(text)
    assert s.consent == "declined"


@pytest.mark.parametrize("text", ["हाँ, कोई बात नहीं, सहमत हूँ", "haan, koi dikkat nahi, main sahmat hoon", "I agree",
                                  "Yes, I understand and I agree.", "No no, I agree, go ahead and record it",
                                  "नहीं नहीं, मैं सहमत हूँ, आप रिकॉर्ड कर लीजिए"])
def test_no_problem_idioms_and_plain_english_agreement_are_consent(text):
    s = Session(lang="en")
    to_final_consent(s)
    s.hear(text)
    assert s.consent == "given"


@pytest.mark.parametrize("text", ["हाँ... नहीं... मतलब हाँ, सहमत हूँ", "हाँ सहमत हूँ, मत करो रिकॉर्ड"])
def test_a_yes_and_a_no_together_decide_nothing(text):
    s = Session(lang="en")
    to_final_consent(s)
    s.hear(text)
    assert s.consent is None and s.state == "final_consent"  # asked again, never declined or sealed on a guess


@pytest.mark.parametrize("text", ["बोलिए ना हाँ", "haan, koi problem nahi, shuru kijiye", "haan bolo, kya hai?", "Let's start"])
def test_these_start_the_explanation(text):
    s = Session(lang="en")
    s.start()
    s.hear(text)
    assert s.state == "explain"


@pytest.mark.parametrize("text", ["नहीं अभी नहीं, बाद में बात करते हैं", "अभी टाइम नहीं है, बाद में फ़ोन करना", "I'm busy, call me later"])
def test_not_now_at_the_start_books_a_later_call(text):
    s = Session(lang="en")
    s.start()
    s.hear(text)
    assert s.consent == "later" and s.state == "done" and any(c["case"] == "CALLBACK" for c in _cases(s))


def test_three_unusable_answers_at_the_consent_end_kindly_instead_of_looping():
    s = Session(lang="en")
    to_final_consent(s)
    for _ in range(3):
        s.hear("hmm")
    assert s.state == "done" and s.consent == "not_given"
    assert any(c["case"] == "CALLBACK" for c in _cases(s))


def test_three_unusable_answers_at_the_start_end_kindly():
    s = Session(lang="en")
    s.start()
    for _ in range(3):
        s.hear("hmm")
    assert s.state == "done" and s.consent == "not_started"


# ---- only a request aimed at Samjho ends the call (simulator and code audit, 30 Nov) ------------------
@pytest.mark.parametrize(
    "text",
    ["बेटा परेशान मत करो, मम्मी फ़ोन पर बात कर रही है", "Don't hang up, I'm just getting my glasses",
     "मैं समय बर्बाद नहीं करना चाहती, जल्दी बताइए", "टीवी बंद करो बेटा", "पति कह रहे हैं फोन रख दो, पर मुझे सुनना है",
     "मुझे किसी और से बात नहीं करनी, आप ही बताइए", "aap toh asli insaan lagti ho", "Am I talking to a real person?"],
)
def test_asides_negations_and_questions_do_not_end_the_call(text):
    s = Session(lang="en")
    to_teachback(s)
    s.hear(text)
    assert s.state != "done" and s.consent is None


@pytest.mark.parametrize(
    "text",
    ["I want to talk to someone from the bank", "मुझे किसी इंसान से बात करनी है", "बस करो, मुझे कुछ नहीं समझना",
     "Stop, I am busy, call me later"],
)
def test_real_requests_to_stop_or_for_a_person_end_politely(text):
    s = Session(lang="en")
    to_teachback(s)
    s.hear(text)
    assert s.state == "done" and s.consent == "stopped"


def test_a_clear_yes_with_her_own_goodbye_is_consent_not_a_stop():
    s = Session(lang="en")
    to_final_consent(s)
    s.hear("haan main samajh gayi aur sahmat hoon, ab phone rakhti hoon")
    assert s.consent == "given"


def test_a_dropped_call_is_sealed_as_incomplete_with_a_callback():
    s = Session(lang="en")
    to_teachback(s)
    events = s.abandon("the line dropped")
    record = next(e for e in events if e["type"] == "record")["record"]
    assert s.consent == "incomplete" and record["consent"] == "incomplete"
    assert any(e["type"] == "case" and e["case"] == "CALLBACK" for e in events)
    assert verify(record["entries"], record["seal_sha256"])
    assert s.abandon("again") == []  # once sealed, nothing more


# ---- private means private; reports and worries are heard wherever they are said (30 Nov) --------------
_ALL_RIGHT = "adtaalis hazaar chaar sau das haath mein, pandrah sau nabbe kategi, har hafte ek hazaar pachaanve, kul chhappan hazaar nau sau chaalees"


def to_alone(s: Session) -> None:
    to_teachback(s)
    s.hear(_ALL_RIGHT)
    assert s.state == "alone"


@pytest.mark.parametrize("text", ["नहीं, पति पास में बैठे हैं", "officer saath mein hain", "No, my husband is sitting with me",
                                  "akeli nahi hoon", "बाद में"])
def test_with_someone_near_the_private_question_is_not_asked_now(text):
    s = Session(lang="en")
    to_alone(s)
    out = says(s.hear(text))
    assert "I will not ask it now" in out[0]["en"] and s.state == "final_consent"
    assert s.private_asked is False and s.extra_money_reported is None  # not "no coercion": not asked
    assert any(c["case"] == "CALLBACK" for c in _cases(s))


@pytest.mark.parametrize("text", ["हाँ, अकेली हूँ", "कोई नहीं है", "yes, I am alone", "haan"])
def test_alone_she_hears_the_private_question(text):
    s = Session(lang="en")
    to_alone(s)
    s.hear(text)
    assert s.state == "private" and s.private_asked is True


@pytest.mark.parametrize(
    "text",
    ["नहीं नहीं, ऐसा कुछ नहीं... बस वो बोले थे कि 500 दे देना चाय पानी के लिए", "field officer bola 500 rupaye do tabhi loan pass hoga",
     "He asked me to pay him a small processing amount separately", "officer ne kaha 500 rupaye do warna loan nahi milega"],
)
def test_a_concrete_demand_is_a_report_even_after_no_no(text):
    s = Session(lang="en")
    to_alone(s)
    s.hear("haan")
    s.hear(text)
    assert s.extra_money_reported is True and any(c["case"] == "HOLD_REVIEW" for c in _cases(s))


@pytest.mark.parametrize(
    "text",
    ["ji nahi", "जी नहीं", "हाँ जी सब ठीक है, कोई दिक्कत नहीं", "No, nobody threatened me or asked me for money",
     "maine vaada kiya hai ki time pe bharungi, kisi ne kuch nahi maanga"],
)
def test_a_plain_no_raises_no_hold(text):
    s = Session(lang="en")
    to_alone(s)
    s.hear("haan")
    out = " ".join(x["en"] for x in says(s.hear(text)))
    assert s.extra_money_reported is False and not any(c["case"] == "HOLD_REVIEW" for c in _cases(s))
    assert "threaten" not in out


def test_a_demand_mentioned_during_the_explanation_is_held_at_once():
    s = Session(lang="en")
    s.start()
    s.hear("yes")
    out = says(s.hear("officer ne 500 rupaye liye, chai pani ke liye"))
    assert "This demo cannot send a complaint." in out[0]["en"]
    assert out[-1]["en"] == "Any other question? Otherwise say 'next'."  # then the same question again
    assert s.extra_money_reported is True and s.state == "explain"


def test_a_worry_about_paying_is_flagged_for_the_lender_not_answered_as_a_missed_payment():
    s = Session(lang="en")
    s.start()
    s.hear("yes")
    out = says(s.hear("itna har hafte nahi bhar paungi, pati ki kamai 3000 hafte ki hai"))
    assert "half of its income" in out[0]["en"] and "late charge" not in " ".join(x["en"] for x in out)
    assert any(c["case"] == "AFFORDABILITY_REVIEW" for c in _cases(s)) and s.state == "explain"


def test_a_worry_said_with_an_answer_is_flagged_and_the_answer_still_graded():
    s = Session(lang="en")
    to_check(s)
    s.hear("1590")
    ev = s.hear("1095 मुश्किल से भर पाऊँगी")
    assert facts(ev).get("instalment") == "green"
    assert any(c["case"] == "AFFORDABILITY_REVIEW" for c in _cases(s))


def test_what_if_i_miss_a_payment_is_a_question_not_an_affordability_flag():
    s = Session(lang="en")
    s.start()
    s.hear("yes")
    s.hear("agar main nahi bhar payi to kya hoga?")
    assert not any(c["case"] == "AFFORDABILITY_REVIEW" for c in _cases(s))


# ---- the grader fails closed on how people really answer (simulator and code audit, 30 Nov) -------------
@pytest.mark.parametrize(
    "text, fact, status, said",
    [
        ("हाथ में 48,410... नहीं, पूरे 50,000 आएंगे", "cash_in_hand", "red", 50000),  # was a false green
        ("48 hazaar... nahi nahi 48,410 haath mein aayenge", "cash_in_hand", "green", 48410),
        ("aapne bola 48,410 milenge, lekin mere hisaab se pura 50,000 haath mein aayega", "cash_in_hand", "red", 50000),
        ("48,410 nahi, pura 50,000 haath mein aayega", "cash_in_hand", "red", 50000),
        ("हाथ में 47 हज़ार आएँगे", "cash_in_hand", "amber", 47000),  # was green within 3%
        ("1000 fees, 590 bima katega", "deductions", "green", 1590),
        ("हर सात दिन में 1095 भरने हैं", "instalment", "green", 1095),
    ],
)
def test_self_corrections_echoes_and_near_misses(text, fact, status, said):
    v = grade(text, SAMPLE_LOAN, None)
    assert v[fact].status == status and v[fact].said == said


@pytest.mark.parametrize(
    "text, said",
    [("हर हफ्ते... नहीं नहीं, हर महीने भरना है", "monthly"), ("weekly, wait no, monthly", "monthly"),
     ("Every Monday", "weekly"), ("1095/week", "weekly")],
)
def test_the_schedule_she_ends_on_is_her_answer(text, said):
    assert grade(text, SAMPLE_LOAN, "frequency")["frequency"].said == said


def test_two_different_amounts_without_a_correction_are_not_an_answer():
    v = grade("56940... ya shayad 59640, yaad nahi", SAMPLE_LOAN, "total")
    assert v["total"].status == "amber" and v["total"].reason == "said two different amounts"


@pytest.mark.parametrize("text", ["भैया मैं बताता हूँ, इसके हाथ में 48410 आएँगे", "total 56940 hai, bol do madam"])
def test_someone_else_answering_for_her_is_not_graded(text):
    s = Session(lang="en")
    to_teachback(s)
    out = says(s.hear(text))
    assert "I would like to hear it from you" in out[0]["en"]
    assert all(v.status == "grey" for v in s.verdicts.values()) and s.state == "teachback"


# ---- buried questions, colloquial numbers, tone and endings (simulator and reviews, 30 Nov) -------------
@pytest.mark.parametrize("text", ["नहीं नहीं, आप शुरू करिए, मैं सुन रही हूँ", "No no, please go ahead, sorry I was talking to my son"])
def test_an_emphatic_no_no_before_go_ahead_starts(text):
    s = Session(lang="en")
    s.start()
    s.hear(text)
    assert s.state == "explain"


@pytest.mark.parametrize(
    "text, expect",
    [
        ("agar kisi hafte kisht nahi bhar payi to kya hoga?", "late charge"),
        ("monthly kitna dena hai?", "every week, not every month"),
        ("is it every week or every month?", "every week, not every month"),
        ("So basically I get the full fifty thousand in my hand, right?", "48,410"),
        ("आगे बढ़ो पर पहले ये बताओ कि किस्त कहाँ जमा करनी है, बैंक में या दीदी को", "Always take a receipt"),
        ("Why is the total so high? I only took fifty thousand", "32.8 percent"),
    ],
)
def test_buried_questions_get_the_answer_they_ask_for(text, expect):
    from app.answer import fixed_answer

    assert expect in fixed_answer(text, SAMPLE_LOAN)["en"]


@pytest.mark.parametrize(
    "text, target, fact, said",
    [
        ("Ten ninety five", "instalment", "instalment", 1095),
        ("fifteen ninety cut hoga", "deductions", "deductions", 1590),
        ("हर हफ्ते एक हज़ार... एक हज़ार पंचानवे देने हैं", None, "instalment", 1095),
    ],
)
def test_colloquial_and_restarted_numbers(text, target, fact, said):
    v = grade(text, SAMPLE_LOAN, target)
    assert v[fact].status == "green" and v[fact].said == said


def test_every_seven_days_is_weekly():
    assert grade("हर सात दिन में 1095 देने हैं", SAMPLE_LOAN, None)["frequency"].said == "weekly"


def test_nothing_cut_and_the_full_amount_in_hand_are_the_classic_miss_in_words():
    v = grade("kuch nahi katega, poora milega", SAMPLE_LOAN, None)
    assert v["deductions"].status == "red" and v["cash_in_hand"].status == "red"


def test_a_coached_no_at_the_private_question_is_not_a_clean_no():
    s = Session(lang="en")
    to_alone(s)
    s.hear("haan")
    s.hear("मैडम बोलो नहीं, कुछ नहीं माँगा")
    assert s.private_asked is False and s.extra_money_reported is None


def test_what_do_you_mean_at_the_private_question_explains_it_plainly():
    s = Session(lang="en")
    to_alone(s)
    s.hear("haan")
    out = says(s.hear("kya matlab? kaun se paise?"))
    assert "like a file charge or tea money" in out[0]["en"]


def test_no_choice_so_yes_is_reluctance_not_a_did_not_catch():
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear("Not really, but I don't have a choice, so yes"))
    assert "Saying no is completely fine" in out[0]["en"] and s.consent is None


def test_a_question_inside_the_teach_back_is_answered():
    s = Session(lang="en")
    to_teachback(s)
    out = " ".join(x["en"] for x in says(s.hear("हाथ में 48410 आएंगे, पर ये बताइए कि बीमा क्यों लिया है?")))
    assert "The insurance is there so that" in out


def test_kya_bola_asks_the_same_question_again():
    s = Session(lang="en")
    to_check(s)
    asked = s._prompt["en"]
    out = says(s.hear("kya bola aapne?"))
    assert out[0]["en"] == "Of course, again: " + asked


def test_every_ending_of_the_final_question_leaves_her_the_numbers():
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear("haan, main samajh gayi aur sahmat hoon"))
    assert out[0]["en"].startswith("Remember: Rs 48,410 in your hand, Rs 1,095 every week, Rs 56,940 in total.")


def test_the_intro_does_not_promise_a_private_conversation():
    out = says(Session(lang="en").start())[0]["en"]
    assert "private" not in out and "You can say no or stop at any time" in out


def test_a_count_of_weeks_after_a_full_stop_is_not_an_amount():
    t = "साल भर यानी कि 52. हफ्तों तक मुझे लगभग. 1095 रुपये देखना देना वापस देना होगा। सही है ना?"
    v = grade(t, SAMPLE_LOAN, "instalment")
    assert v["instalment"].status == "green" and v["instalment"].said == 1095  # was amber "52" (30 Nov retest)


@pytest.mark.parametrize(
    "text, fact, status",
    [("1052", "instalment", "amber"), ("gyarah sau", "instalment", "green"), ("1100", "instalment", "green"),
     ("1500", "deductions", "amber"), ("1600", "deductions", "green"), ("56,000", "total", "amber"),
     ("57 hazaar", "total", "green")],
)
def test_green_means_the_figure_give_or_take_a_rounding(text, fact, status):
    assert grade(text, SAMPLE_LOAN, fact)[fact].status == status  # "1052" was green for 1,095 on the 30 Nov retest


@pytest.mark.parametrize(
    "text, fact, said",
    [("hand में forty eight four ten", "cash_in_hand", 48410), ("total fifty-six thousand nine forty", "total", 56940),
     ("total fifty six nine forty", "total", 56940)],
)
def test_indian_english_ways_of_saying_the_big_amounts(text, fact, said):
    v = grade(text, SAMPLE_LOAN, None)
    assert v[fact].status == "green" and v[fact].said == said  # "nine forty" after "thousand" was read as 56,009


def test_a_demand_said_at_the_final_question_is_held_and_consent_asked_again():
    s = Session(lang="en")
    to_final_consent(s)
    out = says(s.hear("officer ne 500 rupaye liye the, chai pani ke liye"))
    assert s.extra_money_reported is True and any(c["case"] == "HOLD_REVIEW" for c in _cases(s))
    assert "This demo cannot send a complaint." in out[0]["en"] and s.consent is None


def test_a_bug_in_one_turn_asks_her_to_say_it_again_instead_of_crashing(monkeypatch):
    s = Session(lang="en")
    s.start()

    def boom(text):
        raise RuntimeError("simulated bug")

    monkeypatch.setattr(s, "_hear", boom)
    out = says(s.hear("haan"))
    assert out[0]["en"] == "Sorry, I did not catch that. Please say it again."
    assert any(e["kind"] == "error" for e in s.ledger.entries)


# From the filmed volunteer call (30 Nov, 13:55): the speech to text split amounts into pieces, and "I want to
# ask" at consent was taken as wanting time to think, so the call ended before her answer.
def test_amounts_split_by_speech_to_text_are_joined():
    total = grade("कुल मिलाकर. 56. 1000. 940 क्या?", SAMPLE_LOAN, "total")["total"]
    inst = grade("कितने रुपये देने होंगे? हर हफ्ते। 1. 1000 ₹95 देना। होगा ना?", SAMPLE_LOAN, "instalment")["instalment"]
    assert (total.status, total.said) == ("green", 56940.0)
    assert (inst.status, inst.said) == ("green", 1095.0)


def test_wanting_to_ask_a_question_at_consent_is_not_deferral():
    s = Session(lang="en")
    to_final_consent(s)
    s.hear("बस एक और बात मैं पूछना चाहता हूँ 50,000 से 56,940 रुपये कैसे बन गए interest rate कितना है यहाँ?")
    assert s.consent is None and s.state == "final_consent"


def test_asking_the_husband_first_is_still_deferral():
    for said in ("हाँ ठीक है लेकिन मेरे पति से पूछना पड़ेगा", "ghar pe pooch ke bataungi", "सोच के बताऊँगी"):
        s = Session(lang="en")
        to_final_consent(s)
        s.hear(said)
        assert s.consent == "deferred", said


# Take 2 of the filmed volunteer call (30 Nov, 14:06).
def test_take_two_teachback_grades_what_she_said():
    t = ("ठीक है, मैं बताती हूँ। कुल मिलाकर 50,000 में से 1,500। 90 रुपये। का कम होगा और उसके बाद हाथ में 48410 रुपये "
         "आएंगे ना और उसके बाद 1000 ₹95 हर हफ्ते वापस करना होगा और ऐसे")
    v = grade(t, SAMPLE_LOAN, None)
    assert {f: (v[f].status, v[f].said) for f in ("cash_in_hand", "deductions", "instalment")} == {
        "cash_in_hand": ("green", 48410.0), "deductions": ("green", 1590.0), "instalment": ("green", 1095.0)}


def test_a_question_about_weeks_during_the_check_is_answered():
    s = Session(lang="en")
    s.start(), s.hear("haan"), s.hear("aage")
    s.hear("हाथ में 48410 रुपये आएंगे और 1590 कटेंगे")
    out = [e["en"] for e in s.hear("कितने हफ्तों तक देना होगा?") if e["type"] == "say"]
    assert "52 weeks" in out[0]


def test_a_total_question_with_a_wrong_figure_gets_the_total():
    from app.answer import fixed_answer
    from app.lines import good_question
    assert "56,940" in fixed_answer("कुल मिलाकर 50,000 रुपये देना है क्या?", SAMPLE_LOAN)["en"]
    assert not any(good_question(i)["en"].lower().startswith("yes") for i in range(4))

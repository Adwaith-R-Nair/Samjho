"""Spoken precision, independent of the configured grading tolerances."""
from dataclasses import replace

import pytest

from app import lines
from app.flow import Session
from app.grade import grade
from app.loan import SAMPLE_LOAN, SECOND_LOAN, truth
from app.loans import from_fields
from app.numwords import english_words, hindi_words, rupees_en, rupees_hi
from app.record import verify_record


def opening(lang="en", loan=SAMPLE_LOAN):
    s = Session(loan=loan, lang=lang, synthetic=True)
    s.start()
    s.hear("yes")
    s.hear("next")
    assert s.state == "teachback"
    return s


def spoken(events):
    return [e for e in events if e["type"] == "say"]


@pytest.mark.parametrize("lang,reply", [
    ("en", "48000 in hand, 1600 fees, 1100 weekly, total 57000"),
    ("hi", "हाथ में 48000, 1600 फीस, हर हफ्ते 1100, कुल 57000"),
])
def test_rounded_open_answer_gets_one_precise_line_and_no_extra_probe(lang, reply):
    s = opening(lang)
    response, privacy = spoken(s.hear(reply))
    assert s.state == "alone" and privacy["en"] == lines.alone_check()["en"]
    for fact in ("cash_in_hand", "deductions", "instalment", "total"):
        amount = truth(s.loan, fact)
        assert rupees_en(amount) in response["en"]
        assert rupees_hi(amount) in response["hi"]
        assert response["text"] == response[lang]
    assert "Wonderful" not in response["en"] and "सब कुछ सही" not in response["hi"]
    assert s.summary()["right_first_answer"] == 5
    s.hear("yes")
    s.hear("no")
    s.hear("no")
    record = s.record()
    assert record["consent"] == "declined" and record["right_after_samjho"] == 5
    assert verify_record(record)


@pytest.mark.parametrize("lang", ["hi", "en"])
@pytest.mark.parametrize("fact,reply", [
    ("cash_in_hand", "48000 in hand"), ("deductions", "1600 deducted"),
    ("instalment", "1100 weekly"), ("total", "total 57000"),
])
def test_partial_answer_only_reads_back_the_rounded_term(lang, fact, reply):
    s = opening(lang)
    first = spoken(s.hear(reply + ", synthetic-marker"))[0]
    assert first["text"] == first[lang]
    assert "synthetic-marker" not in str(first)
    assert s.verdicts[fact].status == "green"
    for key in ("cash_in_hand", "deductions", "instalment", "total"):
        amount = truth(s.loan, key)
        assert (rupees_en(amount) in first["en"]) == (key == fact)
        assert (rupees_hi(amount) in first["hi"]) == (key == fact)


@pytest.mark.parametrize("lang,reply", [("en", "48000"), ("hi", "अड़तालीस हज़ार")])
def test_cash_retry_is_credited_but_never_called_exact(lang, reply):
    s = opening(lang)
    s.hear("50000 in hand, 1590 fees, 1095 every week, 56940 total")
    assert s.target == "cash_in_hand" and s.rounds[s.target] == 1
    first = spoken(s.hear(reply))[0]
    assert "Rs 48,410" in first["en"] and rupees_hi(48410) in first["hi"]
    assert "exactly right" not in first["en"] and "बिल्कुल सही" not in first["hi"]
    assert s.state == "alone"
    assert s.summary()["right_first_answer"] == 4
    assert s.summary()["right_after_samjho"] == 5


def test_volunteered_rounding_is_corrected_even_when_the_requested_figure_is_exact():
    s = opening()
    s.hear("48410 in hand")
    assert s.target == "deductions"
    response = spoken(s.hear("1590 deducted, 1100 every week, total 57000"))[0]
    assert "Rs 1,095" in response["en"] and "Rs 56,940" in response["en"]
    assert "Rs 1,590" not in response["en"] and "exactly right" not in response["en"]
    assert s.state == "alone"


def test_readback_uses_the_active_statement_and_preserves_the_original_answer():
    s = opening(loan=SECOND_LOAN)
    response = spoken(s.hear("28900 in hand"))[0]
    assert "Rs 29,000" in response["en"] and rupees_hi(29000) in response["hi"]
    assert "48,410" not in response["en"]
    assert s.verdicts["cash_in_hand"].said == 28900


@pytest.mark.parametrize("reply", [
    "अगली सोमवार", "अगली सोमवार को।", "अगली किस्त सोमवार को", "अगली किस्त अगले सोमवार को भरनी है।",
    "अगली सोमवार को किस्त देनी है", "अगली मंडे को", "अगले सोमवार", "agli somvar", "agli somwar ko",
    "अगली सोमवार को भरना है", "अगले सोमवार को देनी होगी", "agli somvaar ko dena hai",
    "agli somvaar", "Agli Monday ko.", "agli kist agle somvaar ko", "next Monday", "on next Monday.",
])
def test_only_the_monday_recheck_supplies_the_anchor(reply):
    assert "frequency" not in grade(reply, SAMPLE_LOAN)
    assert grade(reply, SAMPLE_LOAN, "frequency", monday_recheck=False)["frequency"].status != "green"
    s = opening()
    s.hear("48410 in hand, 1590 cut, 1095 every month, total 56940")
    assert s.target == "frequency" and s.rounds["frequency"] == 1
    s.hear(reply)
    assert s.state == "alone" and s.verdicts["frequency"].status == "green"


def test_first_frequency_question_does_not_imply_monday():
    s = opening()
    s.hear("48410 in hand, 1590 cut, 1095 instalment, total 56940")
    assert s.target == "frequency" and not s.rounds["frequency"]
    s.hear("अगली सोमवार को")
    assert s.target == "frequency" and s.verdicts["frequency"].status != "green"


@pytest.mark.parametrize("reply", [
    "next Tuesday", "अगले मंगलवार", "agli mangalvar", "अगली सोमवार नहीं", "अगली सोमवार कभी नहीं",
    "not next Monday", "agli somvar nahi", "agli somvar ya agle mahine", "अगली सोमवार या मंगलवार",
    "next Monday or Wednesday", "next Monday?", "I can't pay next Monday", "next Monday and 17 days",
    "weekly or next Friday", "not weekly, next Monday", "maybe next Monday", "अगली सोमवार दो बार",
    "monthly then next Monday", "next Monday and Tuesday", "every other week starting next Monday",
    "agli somvar nahin agle mangalvar", "अगली बार अगले महीने", "next Mondayish", "agli somvaa",
])
def test_no_credit_for_uncertain_or_inconsistent_weekdays(reply):
    assert grade(reply, SAMPLE_LOAN, "frequency")["frequency"].status != "green"


@pytest.mark.parametrize("loan,rate,spoken_rate", [
    (SAMPLE_LOAN, "32.8", "बत्तीस दशमलव आठ"), (SECOND_LOAN, "35", "पैंतीस"),
    (replace(SAMPLE_LOAN, apr_percent=31.05), "31.05", "इकतीस दशमलव शून्य पाँच"),
])
def test_apr_and_repayment_difference_are_distinct(loan, rate, spoken_rate):
    response = lines.how_total_is_made(loan)
    assert f"{loan.instalments} weekly instalments of {rupees_en(loan.instalment)}" in response["en"]
    assert rupees_en(loan.total_repayable - loan.sanctioned) in response["en"]
    assert f"{rate} percent" in response["en"] and "APR" in response["en"]
    assert "yearly cost" in response["en"] and "statement" in response["en"]
    assert "interest" not in response["en"] and "ब्याज" not in response["hi"]
    assert spoken_rate in response["hi"] and "सालाना लागत" in response["hi"]

@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
@pytest.mark.parametrize("fact,template", [
    ("cash_in_hand", "{} in hand"), ("deductions", "{} deducted"),
    ("instalment", "{} weekly"), ("total", "total {}"),
])
@pytest.mark.parametrize("offset", [-1, 1])
def test_one_rupee_either_side_is_almost_never_exact(lang, loan, fact, template, offset):
    s = opening(lang, loan)
    exact = truth(loan, fact)
    said = exact + offset
    reply = spoken(s.hear(template.format(said)))[0]
    assert s.verdicts[fact].said == said and s.verdicts[fact].status == "green"
    assert reply["text"] == reply[lang]
    assert reply["en"].startswith("Almost correct.") and rupees_en(exact) in reply["en"]
    assert reply["hi"].startswith("लगभग सही।") and rupees_hi(exact) in reply["hi"]


def test_first_and_latest_stay_distinct_when_a_rounded_amount_is_corrected_voluntarily():
    s = opening()
    s.hear("48409 in hand")
    assert s.target == "deductions"
    events = s.hear("1590 deducted, 48410 in hand")
    assert s.verdicts["cash_in_hand"].said == 48410
    assert any(e["type"] == "fact" and e["fact"] == "cash_in_hand" and e["said"] == 48410 for e in events)
    assert "Almost correct" not in spoken(events)[0]["en"]


def test_recheck_one_rupee_out_calls_out_the_difference_before_moving_on():
    s = opening()
    s.hear("50000 in hand, 1590 fees, 1095 every week, 56940 total")
    retry = spoken(s.hear("48411"))[0]
    assert retry["en"] == "Almost correct. You receive Rs 48,410."
    assert retry["hi"].startswith("लगभग सही।")
    assert s.state == "alone" and s.verdicts["cash_in_hand"].said == 48411


@pytest.mark.parametrize("lang,words", [("en", english_words), ("hi", hindi_words)])
@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN])
@pytest.mark.parametrize("fact", ["cash_in_hand", "deductions", "instalment", "total"])
@pytest.mark.parametrize("offset", [-1, 1])
def test_speaking_the_last_rupee_keeps_it_in_the_grade(lang, words, loan, fact, offset):
    s = opening(lang, loan)
    prior = {
        "cash_in_hand": "I don't know",
        "deductions": f"{loan.cash_in_hand} in hand",
        "instalment": f"{loan.cash_in_hand} in hand, {loan.deductions} deducted",
        "total": f"{loan.cash_in_hand} in hand, {loan.deductions} deducted, {loan.instalment} weekly",
    }
    s.hear(prior[fact])
    assert s.target == fact
    exact = truth(loan, fact)
    result = spoken(s.hear(words(exact + offset)))[0]
    assert s.verdicts[fact].said == exact + offset
    assert result["en"].startswith("Almost correct.") and rupees_en(exact) in result["en"]
    assert result["hi"].startswith("लगभग सही।") and rupees_hi(exact) in result["hi"]


@pytest.mark.parametrize("lang,answer", [
    ("hi", "हाथ में 96800, 3200 फीस, हर हफ्ते 2219, कुल 111000"),
    ("en", "96800 in hand, 3200 deducted, 2219 weekly, 111000 total"),
])
def test_one_lakh_custom_statement_can_correct_the_last_rupee_and_verify(lang, answer):
    loan, problems = from_fields(dict(loan_id="KFS-LAKH", lender="Demo lender", sanctioned="1,00,000",
                                      processing_fee=2000, insurance=1200, net_disbursed=96800,
                                      instalment=2220, instalments=50, total_repayable="1,11,000",
                                      frequency="weekly", apr_percent=32))
    assert loan and not problems
    s = opening(lang, loan)
    line = spoken(s.hear(answer))[0]
    assert line["en"] == "Almost correct. Each instalment is Rs 2,220."
    assert line["text"] == line[lang] and rupees_hi(2220) in line["hi"]
    assert s.state == "alone" and s.summary()["right_first_answer"] == 5
    s.hear("yes")
    s.hear("no")
    s.hear("no")
    assert s.record()["consent"] == "declined" and verify_record(s.record())

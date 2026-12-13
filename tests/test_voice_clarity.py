"""Check Hindi speech ambiguity independently of recognition provider availability."""
from dataclasses import replace

import pytest

from app import answer
from app.flow import Session
from app.grade import grade
from app.loan import SAMPLE_LOAN, SECOND_LOAN


def ready(channel="browser", lang="hi"):
    session = Session(lang=lang, synthetic=True)
    session.meta["channel"] = channel
    session.start()
    session.hear("yes")
    session.hear("next")
    return session


FACTS = "I get 48410 in hand, 1590 deducted, 1095 instalment, total 56940"


@pytest.mark.parametrize("phrase", ["हर महीना", "हर महिना", "हर महीने", "har mahina", "har maheena"])
def test_monthly_is_red_and_the_prompt_quotes_the_actual_words(phrase):
    result = grade(phrase, SAMPLE_LOAN, "frequency")["frequency"]
    assert (result.status, result.said, result.quote) == ("red", "monthly", phrase)


@pytest.mark.parametrize("phrase", ["हर हफ़्ते? हर महीने", "har mahina har hafte", "weekly monthly"])
def test_conflicting_schedules_do_not_receive_credit(phrase):
    assert grade(phrase, SAMPLE_LOAN, "frequency")["frequency"].status == "grey"


@pytest.mark.parametrize("channel", ["phone", "browser"])
@pytest.mark.parametrize("volunteered", [True, False])
def test_hindi_spoken_week_needs_a_followup_before_green(channel, volunteered):
    s = ready(channel)
    events = s.hear(FACTS.replace("instalment", "har hafte") if volunteered else FACTS)
    if not volunteered:
        events = s.hear("हर हफ्ते")
    assert s.target == "frequency" and s.verdicts["frequency"].status == "grey"
    assert "Monday" in events[-1]["en"] and s.rounds["frequency"] == 0
    assert not any(e.get("fact") == "frequency" and e["status"] == "green" for e in events)
    assert "Monday" in s.hear("What is the interest rate?")[-1]["en"]
    s.hear("अगले सोमवार")
    assert s.state == "alone" and s.summary()["right_after_samjho"] == 5


def test_monthly_after_a_misheard_week_needs_a_repair():
    s = ready()
    s.hear(FACTS)
    s.hear("har hafte")
    s.hear("हर महीना")
    assert s.verdicts["frequency"].status == "red"
    assert s.rounds["frequency"] == 1
    s.hear("7 दिन")
    assert s.state == "alone" and s.summary()["right_first_answer"] == 4


@pytest.mark.parametrize("channel,lang", [("typed", "hi"), ("phone", "en"), ("browser", "en")])
def test_other_routes_do_not_repeat_a_clear_schedule(channel, lang):
    s = ready(channel, lang)
    s.hear(FACTS.replace("instalment", "every week"))
    assert s.state == "alone"


@pytest.mark.parametrize("unclear", ["अक्की हूँ", "अकी हूँ।", "akki hu"])
def test_unclear_privacy_repeats_the_question_and_waits_for_confirmation(unclear):
    s = ready()
    s.hear(FACTS.replace("instalment", "every week"))
    s.hear("अगले सोमवार")
    assert s.state == "alone"
    retry = s.hear(unclear)
    assert "अकेली" in retry[-1]["hi"] and "हाँ" in retry[-1]["hi"] and "नहीं" in retry[-1]["hi"]
    assert s.private_asked is None and s.state == "alone"
    s.hear("हाँ, मैं अकेला हूँ।")
    assert s.private_asked and s.state == "private"


@pytest.mark.parametrize("loan", [SAMPLE_LOAN, SECOND_LOAN, replace(SAMPLE_LOAN, apr_percent=31.05)])
def test_extra_rupees_include_exact_annual_cost_without_inventing_interest(loan):
    reply = answer.fixed_answer("What is the reason for the additional 6400?", loan)
    assert "APR" in reply["en"] and f"{loan.apr_percent:g} percent" in reply["en"]
    assert "No separate interest rate" in reply["en"] and "ए पी आर" in reply["hi"]
    if loan.apr_percent == 31.05:
        assert "दशमलव शून्य पाँच" in reply["hi"]
        assert "दशमलव शून्य पाँच" in answer.fixed_answer("What is the interest rate?", loan)["hi"]
    assert "6,400" not in reply["en"]

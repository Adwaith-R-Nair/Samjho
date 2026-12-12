"""A weekly loan needs one payment a week, including in mixed-language replies."""

import pytest

from app.flow import Session
from app.grade import grade
from app.hi_numbers import parse_frequency
from app.loan import SAMPLE_LOAN


@pytest.mark.parametrize("phrase", [
    "every other week", "every second week", "alternate weeks", "every 2 weeks",
    "once every fourteen days", "हर दूसरे हफ़्ते", "हर २ हफ्ते", "har doosre hafte",
    "har dusre week", "हर second week", "हर चौदह दिन", "fortnightly", "every 2nd week",
])
def test_alternate_weeks_are_fortnightly(phrase):
    assert parse_frequency(phrase) == "fortnightly"
    for target in (None, "frequency"):
        v = grade(f"1095 {phrase}", SAMPLE_LOAN, target)["frequency"]
        assert v.status == "red" and v.said == "fortnightly"


@pytest.mark.parametrize("phrase", [
    "twice a week", "twice weekly", "two payments per week", "three times every week",
    "2 times a week", "हफ्ते में दो बार", "हर हफ़्ते २ बार", "हर सप्ताह दो किस्तें",
    "hafte me do baar", "har hafte 2 times", "week mein दो बार", "do baar har hafte",
    "twice every seven days", "twice in a week", "2 payments in a week",
])
def test_multiple_payments_in_a_week_need_a_repair(phrase):
    for target in (None, "frequency"):
        v = grade(phrase, SAMPLE_LOAN, target)["frequency"]
        assert v.status == "red" and v.said == "multiple times a week"


@pytest.mark.parametrize("phrase", [
    "not weekly", "not a week", "not every Monday", "not per week", "not every seven days",
    "not once a week", "not next Monday", "not in 7 days", "never weekly", "I don't pay weekly",
    "हर सात दिन नहीं", "हर सोमवार नहीं", "har hafte nahi", "agle somvar nahi", "17 days",
    "हर १७ दिन", "weekly or monthly", "once a week or once a month", "a week or two weeks",
    "every Monday or every month", "bi-weekly", "weekly, sorry, not weekly",
    "every third week", "every 4th week", "हर तीसरे हफ्ते", "har teesre hafte",
    "I don't pay every Monday", "I do not pay the instalment weekly", "weekly, twice a week",
])
def test_unclear_or_negated_schedule_never_gets_credit(phrase):
    assert parse_frequency(phrase) != "weekly"
    for target in (None, "frequency"):
        v = grade(phrase, SAMPLE_LOAN, target).get("frequency")
        assert v is None or v.status != "green"


@pytest.mark.parametrize("phrase", [
    "weekly", "once a week", "once every week", "one payment per week", "one time a week",
    "every 7 days", "every seven days", "हर सात दिन", "हर ७ दिन", "every Monday",
    "har hafte ek baar", "हफ़्ते में एक बार", "हर सप्ताह १ बार", "har hafte do hazaar",
    "not monthly, weekly", "mahine nahi, har hafte", "twice a week, sorry, once a week",
])
def test_one_weekly_payment_still_passes(phrase):
    for target in (None, "frequency"):
        assert grade(phrase, SAMPLE_LOAN, target)["frequency"].status == "green"


def test_wait_for_the_payout_does_not_establish_payment_frequency():
    assert "frequency" not in grade("I get 48410 in hand in 7 days", SAMPLE_LOAN)


def test_full_answer_with_wrong_schedule_only_repairs_the_schedule():
    session = Session(lang="en", synthetic=True)
    session.start()
    session.hear("yes")
    session.hear("next")
    session.hear("I get 48410 in hand, 1590 deducted, 1095 every other week, total 56940")
    assert session.target == "frequency"
    assert session.first_answer["frequency"] == "red"
    assert session.summary()["right_first_answer"] == 4
    session.hear("next Monday")
    assert session.state == "alone"
    assert session.summary()["right_after_samjho"] == 5

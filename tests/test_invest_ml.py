"""Malayalam transcript and rupee checks for the isolated SIP practice."""

import pytest

from app.invest import InvestRequest, Plan, SipPractice
from app.invest_ml import _words
from app.ml_numbers import words as loan_words
from app.sip_math import simulate


def test_malayalam_scenario_and_same_calculations_as_english():
    request = InvestRequest(lang="ml")
    ml = SipPractice(request.lang, request.plan())
    en = SipPractice("en")
    for text, equivalent, expected in [
        ("", "", "start"),
        ("താരതമ്യം ചെയ്യൂ", "compare", "compare"),
        ("മാസം രണ്ടായിരം രൂപ", "invest 2000", "compare"),
        ("വിപണി ഇടിഞ്ഞാൽ", "market crash", "crash"),
        ("ബജറ്റ്", "check budget", "budget"),
        ("ചോദ്യം ചോദിക്കൂ", "quiz me", "risk"),
        ("ഇല്ല", "no", "correct"),
        ("കൂടുതൽ യൂണിറ്റ്", "more units", "complete"),
        ("നിർത്തൂ", "stop", "stop"),
    ]:
        event, say = ml.hear(text) if text else ml.start()
        reference, english = en.hear(equivalent) if equivalent else en.start()
        assert event == reference
        assert event["intent"] == expected
        assert say["en"] == english["text"] != say["text"]
        assert any("ഀ" <= char <= "ൿ" for char in say["text"])
        if expected == "budget":
            assert event["model"] == simulate(2000, 6000, True)
            assert "മുന്നൂറ്റി എൺപത് രൂപ കുറവാണ്" in say["text"]
        if expected == "crash":
            assert "ഇരുപത് ശതമാനം" in say["text"] and "ലാഭം ഉറപ്പല്ല" in say["text"]
    assert ml.done and ml.hear("താരതമ്യം") == [] and ml.nudge() == []


@pytest.mark.parametrize("text,amount", [
    ("മാസം ൨൦൦൦ രൂപ", 2000),
    ("ഓരോ മാസവും ₹2,500", 2500),
    ("മാസം ₹ 10,000 രൂപ.", 10000),
    ("മാസത്തിൽ നൂറ് രൂപ", 100),
    ("ആയിരത്തി അഞ്ഞൂറ്", 1500),
    ("എസ് ഐ പി അയ്യായിരം രൂപ", 5000),
    ("മാസം രണ്ട് ആയിരം രൂപ", 2000),
    ("Invest 3500 per month", 3500),
])
def test_monthly_input_changes_only_one_field(text, amount):
    session = SipPractice("ml", Plan(amount=800, budget=10000, shock=True))
    event, _ = session.hear(text)
    assert event["plan"] == Plan(amount=amount, budget=10000, shock=True).model_dump()
    assert event["model"] == simulate(amount, 10000, True)


@pytest.mark.parametrize("text,budget", [
    ("ബജറ്റ് പൂജ്യം", 0),
    ("ബഡ്ജറ്റ് ൬൦൦൦", 6000),
    ("ചെലവ് കഴിഞ്ഞ് ഏഴായിരം രൂപ", 7000),
    ("എന്റെ ബജറ്റ് അമ്പതിനായിരം", 50000),
])
def test_malayalam_budget(text, budget):
    event, _ = SipPractice("ml", Plan(amount=1500)).hear(text)
    assert event["intent"] == "budget"
    assert event["model"] == simulate(1500, budget, False)


@pytest.mark.parametrize("text", [
    "മാസം 99 രൂപ", "മാസം 10001", "ബജറ്റ് 50001", "ബജറ്റ് -1", "മാസം -2000 രൂപ", "വർഷം 2000 രൂപ",
    "മാസം രണ്ടായിരം രൂപ വേണ്ട", "മാസം രണ്ടായിരം അല്ലെങ്കിൽ അയ്യായിരം", "രണ്ടായിരം രൂപ 10 മാസം",
    "മാസം ൦൨൦൦൦ രൂപ", "മാസം 1,00", "മാസം 2 000", "മാസം 250.50 രൂപ", "മാസം രണ്ടായിരം രൂപ?",
    "മാസം ൨൦൦൦ ബജറ്റ് ൩൦൦൦", "വിപണി 30% ഇടിഞ്ഞാൽ", "ആഴ്ചയിൽ 1000 രൂപ", "2000 രൂപ അല്ല",
])
def test_unclear_or_out_of_range_leaves_plan_unchanged(text):
    before = Plan(amount=1234, budget=7200)
    event, _ = SipPractice("ml", before).hear(text)
    assert event["intent"] == "clarify"
    assert event["plan"] == before.model_dump()


@pytest.mark.parametrize("text,intent", [
    ("എന്റെ ഒടിപി ൧൧൧൧", "private"), ("അക്കൗണ്ട് നമ്പർ 1111", "private"),
    ("ആധാർ നമ്പർ 1111", "private"), ("പിൻ 1234", "private"),
    ("എനിക്ക് ഏത് ഫണ്ട് വാങ്ങണം?", "boundary"), ("മാസം 2000 രൂപ നിക്ഷേപിക്കണോ?", "boundary"),
    ("ഏത് ഫണ്ട് മികച്ചതാണ്?", "boundary"), ("എനിക്കായി എസ്ഐപി തുടങ്ങൂ", "boundary"),
])
def test_sensitive_or_personal_requests_leave_quiz_unchanged(text, intent):
    before = Plan(amount=3456, quiz="units", shock=True)
    event, speech = SipPractice("ml", before).hear(text)
    assert event["intent"] == intent and event["plan"] == before.model_dump()
    assert text not in str([event, speech])


def test_explanations_restore_retry_repeat_and_exit():
    session = SipPractice("ml")
    for text, expected in [
        ("വിപണി ഇടിഞ്ഞാൽ?", "crash"), ("ഇടിവ് മാറ്റൂ", "compare"), ("എന്താണ് എസ് ഐ പി?", "sip"),
        ("എന്താണ് എൻ എ വി?", "nav"), ("ലാഭം ഉറപ്പാണോ?", "risk_info"), ("ചോദ്യം ചോദിക്കൂ", "risk"),
        ("ഇല്ല?", "risk"), ("ഇല്ല അതെ", "risk"), ("അതെ", "retry"), ("ഇല്ല", "correct"),
        ("കുറവ്", "retry"), ("കൂടുതൽ അല്ല", "units"), ("കൂടുതൽ യൂണിറ്റ്?", "units"),
        ("കൂടുതൽ യൂണിറ്റുകൾ", "complete"), ("ക്വിസ്", "risk"), ("ചോദ്യം ഒഴിവാക്കൂ", "compare"),
        ("വീണ്ടും തുടങ്ങൂ", "start"),
    ]:
        output = session.hear(text)
        assert output[0]["intent"] == expected
        assert session.hear("വീണ്ടും പറയൂ") == output
    assert not session.done
    assert session.hear("മതി")[0]["finished"]


@pytest.mark.parametrize("value,spoken", [
    (0, "പൂജ്യം"), (100, "നൂറ്"), (380, "മുന്നൂറ്റി എൺപത്"), (900, "തൊള്ളായിരം"),
    (1000, "ആയിരം"), (12000, "പന്ത്രണ്ടായിരം"), (100000, "ഒരു ലക്ഷം"),
    (24000, "ഇരുപത്തിനാലായിരം"), (25000, "ഇരുപത്തയ്യായിരം"),
    (28446, "ഇരുപത്തിയെട്ടായിരത്തി നാനൂറ്റി നാൽപ്പത്തിയാറ്"),
    (120000, "ഒരു ലക്ഷത്തി ഇരുപതിനായിരം"),
    (142230, "ഒരു ലക്ഷത്തി നാൽപ്പത്തിരണ്ടായിരത്തി ഇരുനൂറ്റി മുപ്പത്"),
])
def test_spoken_malayalam_amounts(value, spoken):
    assert _words(value) == spoken


def test_sip_words_match_loan_pronunciations():
    for value in (50, 52, 400, 590, 600, 685, 1000, 1095, 1100, 1500, 1590, 1600, 29000, 30000, 34250,
                  48000, 48410, 50000, 56000, 56940, 57000):
        assert _words(value) == loan_words(value)

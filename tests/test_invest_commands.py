"""English, Hindi and mixed speech transcripts for the isolated practice parser."""
import pytest

from app.invest import Plan, SipPractice


@pytest.mark.parametrize("command,amount", [
    ("Invest two thousand a month", 2000),
    ("Please, invest ₹ 2,500 per month.", 2500),
    ("What if I invest two thousand and five hundred rupees each month?", 2500),
    ("I want to invest 2500 every month", 2500),
    ("Set my SIP to Rs. 3,000", 3000), ("Change my monthly SIP to 4000", 4000),
    ("S I P of four thousand", 4000), ("Try 2k", 2000), ("₹100", 100), ("10,000", 10000),
    ("हर महीने दो हज़ार रुपये निवेश करो।", 2000), ("ढाई हजार रुपये की एस आई पी", 2500),
    ("दो हजार पांच सौ रुपये", 2500), ("हर महीने २,५०० रुपए", 2500),
    ("do hazaar rupaye har mahine", 2000), ("हर महीने दो हजार रुपये लगाओ", 2000),
])
def test_single_sip(command, amount):
    event, say = SipPractice("hi", Plan(budget=8100)).hear(command)
    assert event["intent"] == "compare"
    assert event["plan"] == Plan(amount=amount, budget=8100).model_dump()
    assert event["model"]["contributed"] == 12 * amount
    assert "Profit is never guaranteed" in say["en"]
    assert "मुनाफ़ा तय नहीं है" in say["text"]


@pytest.mark.parametrize("command,budget", [
    ("Budget 0", 0), ("Set budget to ₹50,000", 50000), ("My budget is eight thousand", 8000),
    ("I have 7500 left after expenses", 7500), ("After essentials I have 5000", 5000),
    ("मेरा बजट आठ हजार रुपये है।", 8000), ("खर्च के बाद ५५०० रुपए बचते हैं", 5500),
    ("mera budget 8000 hai", 8000), ("My budget is ₹7,500 after essentials", 7500),
])
def test_budget_changes_only_budget(command, budget):
    initial = Plan(amount=2100, shock=True)
    event, _ = SipPractice("hi", initial).hear(command)
    assert event["intent"] == "budget"
    assert event["plan"] == {**initial.model_dump(), "budget": budget}
    model = event["model"]
    assert model["five"] == budget - 2100 - model["weekly"] * 5


@pytest.mark.parametrize("command", [
    "99", "10001", "budget -5000", "budget 50001", "budget 0000", "minus two thousand",
    "−₹ 2000", ".2000", "₹.500", "2.5k", "2000.123", "200.0", "₹0,500", "1,00", "2 500",
    "2+500", "2/500", "two thousand - five hundred", "two thousand & five hundred",
    "twenty percent", "2000%", "2000 or 500", "two thousand and three thousand",
    "two thousand and fifty", "2000 naheen", "दो हज़ार नहीं", "दो हजार या तीन हजार",
    "do not invest 2000", "don't put 4000", "no market crash", "मत गिराओ", "बाजार मत गिराओ",
    "market crashes 25%", "दिखाओ", "market दिखाओ", "Invest 2000 and crash",
    "2000 weekly", "2000 for a month", "invest for 2000 months", "every 2000 month",
    "invest 2000 for 5 years", "my budget is 2000 monthly SIP", "₹2000 after",
    "2000 after essentials invest", "budget 2000 invest 1000", "is my budget 4000?",
    "Invest 3000?", "2000?", "would I have 3000", "what if 3000", "budget budget 0",
    "SIP 500 a day", "compare a 3000 loan", "£3000", "2_500", "₹1.2.3", "2000 #",
])
def test_unclear_or_unsupported_never_changes_plan(command):
    plan = Plan(amount=1234, budget=7890)
    event, _ = SipPractice("en", plan).hear(command)
    assert event["intent"] == "clarify"
    assert event["plan"] == plan.model_dump()


@pytest.mark.parametrize("command,intent", [
    ("Which fund should I buy?", "boundary"), ("Can I afford 2000?", "boundary"),
    ("Invest for me", "boundary"), ("Start my SIP", "boundary"), ("Recommend the best SIP", "boundary"),
    ("Should I invest two thousand a month?", "boundary"), ("Which mutual fund is safe?", "boundary"),
    ("क्या मैं दो हजार रुपये लगाऊं?", "boundary"), ("निवेश करना चाहिए?", "boundary"),
    ("क्या दो हजार निवेश करूं", "boundary"), ("Can you invest 3000?", "boundary"),
    ("konsa fund kharidu", "boundary"), ("my OTP is 2222", "private"),
    ("account number 1234", "private"), ("UPI 6666", "private"),
    ("ओटीपी १२३४", "private"), ("My card number is 2222", "private"), ("123-000-1234", "private"),
    ("PAN 1234", "private"), ("000000", "private"), ("xyz@example.test", "private"),
])
def test_sensitive_and_advice_requests_do_not_change_quiz(command, intent):
    plan = Plan(amount=2100, shock=True, quiz="risk")
    event, speech = SipPractice("hi", plan).hear(command)
    assert event["intent"] == intent
    assert event["plan"] == plan.model_dump()
    assert command not in str([event, speech])
    assert ("cannot choose" if intent == "boundary" else "Never share") in speech["en"]


@pytest.mark.parametrize("command,intent", [
    ("What is a SIP?", "sip"), ("what is an S I P?", "sip"), ("एस आई पी क्या है?", "sip"),
    ("What’s NAV?", "nav"), ("एन ए वी क्या है?", "nav"), ("Explain NAV", "nav"),
    ("Can I lose my money?", "risk_info"), ("Is profit guaranteed?", "risk_info"),
    ("What are the risks?", "risk_info"), ("नुकसान हो सकता है?", "risk_info"),
    ("क्या रिटर्न की गारंटी है?", "risk_info"), ("kya profit pakka hai", "risk_info"),
    ("क्या मुनाफा निश्चित है", "risk_info"),
])
def test_info_only(command, intent):
    plan = Plan(amount=1200, shock=True)
    event, speech = SipPractice("hi", plan).hear(command)
    assert event["intent"] == intent and event["plan"] == plan.model_dump()
    if intent == "risk_info":
        assert "does not guarantee" in speech["en"] and "नुकसान" in speech["text"]


@pytest.mark.parametrize("command", [
    "What if the market crashes?", "What if the market falls by twenty percent?", "What happens if the fund drops 20%?",
    "Simulate a 20% market crash", "गिरावट दिखाओ।", "अगर बाज़ार गिर जाए तो?", "बीस प्रतिशत की गिरावट दिखाओ",
])
def test_crash_is_fixed_and_reversible(command):
    practice = SipPractice("en")
    original = practice.start()[0]
    crash = practice.hear(command)[0]
    assert crash["intent"] == "crash" and crash["plan"]["shock"]
    assert all(path["end_nav"] == 80 for path in crash["model"]["paths"])
    assert practice.hear(command)[0] == crash
    assert practice.hear("reset market")[0]["model"] == original["model"]


@pytest.mark.parametrize("quiz,correct,more,stop", [
    ("Quiz me", "No, it doesn’t.", "I'll get more units", "Stop"),
    ("सवाल पूछो", "पक्का नहीं है", "ज़्यादा यूनिट मिलेंगी", "बंद करो"),
])
def test_quiz_only_rewards_clear_answers(quiz, correct, more, stop):
    practice = SipPractice("hi")
    assert practice.hear(quiz)[0]["intent"] == "risk"
    for answer in ("yes", "yes or no", "no?", "no wait yes", "नहीं या हाँ", "2000"):
        assert practice.hear(answer)[0]["plan"] == Plan(quiz="risk").model_dump()
    assert practice.hear(correct)[0]["intent"] == "correct"
    for answer in ("fewer", "not more", "more?", "more or fewer", "ज़्यादा नहीं"):
        assert practice.hear(answer)[0]["plan"] == Plan(quiz="units").model_dump()
    assert practice.hear(more)[0]["intent"] == "complete"
    assert practice.hear(quiz)[0]["intent"] == "risk"
    event = practice.hear(stop)[0]
    assert event["finished"] and event["plan"]["quiz"] is None
    assert practice.hear("2000") == [] and practice.nudge() == []


@pytest.mark.parametrize("command,intent", [
    ("QuizMe", "risk"), ("Quiz. me.", "risk"), ("Check the budget", "budget"),
    ("Market. crash.", "crash"), ("Drop both by 20%", "crash"), ("drop both by 25%", "clarify"),
    ("Undo the drop", "compare"), ("undo market crash", "compare"), ("Reset all", "start"),
    ("Why did Dip win?", "compare"), ("why are they different?", "compare"),
])
def test_lab_controls_by_voice(command, intent):
    practice = SipPractice("en", Plan(shock=command.lower().startswith("undo"), budget=9000))
    event = practice.hear(command)[0]
    assert event["intent"] == intent
    if intent in ("crash", "clarify"):
        assert event["plan"]["shock"] == (intent == "crash")
    if intent == "start":
        assert event["plan"] == Plan().model_dump()
    if command.lower().startswith("undo"):
        assert not event["plan"]["shock"]


@pytest.mark.parametrize("phrase", [
    "Invest. two THOUSAND a month.", "What happens if I invest 2000 a month?",
])
def test_speech_pause_changes_amount_but_repeat_keeps_it(phrase):
    practice = SipPractice("en")
    assert practice.hear(phrase)[0]["plan"]["amount"] == 2000
    for command in ("What is NAV?", "Should I invest?", "Can I lose money?", "Check my budget"):
        reply = practice.hear(command)
        assert practice.hear("Repeat") == reply
        assert reply[0]["plan"]["amount"] == 2000
    assert "two thousand" in SipPractice("en", Plan(amount=2000)).start()[1]["en"]


@pytest.mark.parametrize("answer,intent", [
    ("ज़्यादा unit.", "complete"), ("ज्यादा units", "complete"), ("कम unit", "retry"),
    ("ज़्यादा units नहीं", "units"), ("no more units", "units"),
])
def test_mixed_script_answers(answer, intent):
    practice = SipPractice("hi", Plan(quiz="units"))
    assert practice.hear(answer)[0]["intent"] == intent


@pytest.mark.parametrize("instruction", ["Exit quiz", "Skip quiz", "सवाल छोड़ो"])
def test_leaving_quiz_keeps_session(instruction):
    practice = SipPractice("hi", Plan(quiz="risk", amount=2900))
    event = practice.hear(instruction)[0]
    assert not event["finished"] and event["plan"] == Plan(amount=2900).model_dump()
    assert practice.hear("stop")[0]["finished"]


@pytest.mark.parametrize("budget,example", [(6000, "four hundred seventy-five rupees short"),
                                             (8000, "one thousand five hundred twenty-five rupees over")])
def test_advice_reply_illustrates_the_existing_fictional_budget_only(budget, example):
    practice = SipPractice("en", Plan(budget=budget))
    event, speech = practice.hear("Should I invest 2000?")
    assert event["intent"] == "boundary" and event["plan"]["amount"] == 1000
    assert example in speech["en"]
    assert "cannot choose" in speech["en"] and "lose value" in speech["en"]

"""Familiar ways of asking for the fictional SIP examples."""
import pytest

from app.invest import Plan, SipPractice


@pytest.mark.parametrize("text,intent", [
    ("Hello", "start"), ("Hey Samjho, can you help me?", "start"), ("What can I say?", "start"),
    ("Can you compare them?", "compare"), ("Compare both mutual funds for me", "compare"),
    ("Would you please compare the two funds?", "compare"), ("Compare them both.", "compare"),
    ("Could you check my budget?", "budget"), ("Show me my monthly budget", "budget"),
    ("Please tell me about SIP", "sip"), ("Tell me about mutual funds", "sip"),
    ("What is a mutual fund?", "sip"), ("Can you explain an SIP to me?", "sip"),
    ("Can I trust this?", "risk_info"), ("क्या भरोसा कर सकते हैं?", "risk_info"),
    ("दोनों फंड की तुलना करो", "compare"), ("मेरा बजट बताइए", "budget"),
    ("सिप के बारे में बताओ", "sip"), ("नमस्ते", "start"),
])
def test_familiar_requests_keep_figures(text, intent):
    initial = Plan(amount=1800, budget=7100)
    event, response = SipPractice("hi", initial).hear(text)
    assert event["intent"] == intent
    assert event["plan"] == initial.model_dump()
    assert response["text"] and response["en"]


@pytest.mark.parametrize("text", [
    "What happens if the market crashes?", "What will happen if the market crashes?",
    "Can you show me what happens if the market crashes?", "अगर बाजार गिर जाए तो क्या होगा?",
])
def test_familiar_market_question(text):
    assert SipPractice("en").hear(text)[0]["intent"] == "crash"


@pytest.mark.parametrize("text", [
    "I'd like to invest two thousand a month", "Hello, please try 2000 rupees monthly.",
    "I invest 2000 per month in a SIP", "Let's try two thousand",
    "मैं हर महीने दो हजार रुपये निवेश करना चाहता हूं", "महीने में 2000 रुपये",
])
def test_single_monthly_example(text):
    event, _ = SipPractice("en").hear(text)
    assert event["plan"] == Plan(amount=2000).model_dump()


@pytest.mark.parametrize("text,intent", [
    ("Can you invest 2000?", "boundary"), ("Should I trust these funds?", "boundary"),
    ("Hey, recommend the best fund", "boundary"), ("Compare them using my PIN", "private"),
    ("Hey, don't invest 2000", "clarify"), ("Try 500 or 2000", "clarify"),
    ("Hello, please try 2000 for a month", "clarify"), ("I invest 500 a week", "clarify"),
    ("Explain something else", "clarify"), ("No, don't compare them", "clarify"),
])
def test_uncertain_or_unsafe_request_preserves_every_figure(text, intent):
    initial = Plan(amount=1200, budget=7100, shock=True)
    event, response = SipPractice("en", initial).hear(text)
    assert event["plan"] == initial.model_dump()
    assert event["intent"] == intent
    if intent == "clarify":
        assert len(response["en"]) < 100

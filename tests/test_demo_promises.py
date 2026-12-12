"""The voice demo can mark a concern, but it cannot arrange any follow-up."""

import pytest

from app import lines
from app.flow import Session
from app.loan import SECOND_LOAN
from app.malayalam import MalayalamSession, example_steps


@pytest.mark.parametrize("recording", [False, True])
def test_sample_notice_before_starting(recording):
    greeting = lines.intro(recording)
    assert "sample loan" in greeting["en"] and "personal details" in greeting["en"]
    assert "उदाहरण" in greeting["hi"] and "निजी जानकारी" in greeting["hi"]
    assert ("being recorded" in greeting["en"]) is recording
    assert "lender keeps" not in greeting["en"] and "लेंडर के पास" not in greeting["hi"]


def test_demo_never_promises_delivery_or_a_return_call():
    replies = [
        lines.intro(), lines.where_to_pay(), lines.longer_plan(SECOND_LOAN), lines.noted_for_lender(),
        lines.better_loan(SECOND_LOAN), lines.free_to_say_no(),
        lines.unclear(*lines.FACT_LABEL["deductions"]), lines.private_later(), lines.private_check(),
        lines.private_yes(), lines.report_heard(), lines.sealed(True), lines.declined(), lines.deferred(),
        lines.not_sure_yet(), lines.coached_exit(), lines.unclear_exit(), lines.call_later(),
        lines.affordability_heard(), lines.affordability_hold(), lines.stopped_for_callback(),
        *(reply for _, reply in lines.faq(SECOND_LOAN)),
    ]
    for reply in replies:
        for promise in ("will call", "will talk", "lender will", "will reach the lender",
                        "goes straight", "will look at", "will not go to the field officer", "costs you nothing"):
            assert promise not in reply["en"].lower()
        for promise in ("फ़ोन कर", "बात करेगा", "बात करेंगे", "पास जाएगा", "पास जाएगी",
                        "तक पहुँचेंगे", "लेंडर देगा", "लेंडर बताएगा", "आपको लिखकर बताएगा", "कोई नुकसान नहीं"):
            assert promise not in reply["hi"]
    for report in (lines.report_heard(), lines.private_yes()):
        assert "cannot send a complaint" in report["en"] and "grievance officer" in report["en"]
        assert "शिकायत अधिकारी" in report["hi"]


@pytest.mark.parametrize("lang", ["hi", "en", "ml"])
def test_silence_only_repeats_the_current_task(lang):
    if lang == "ml":
        session = MalayalamSession(synthetic=True)
        turns = example_steps()[:-1]
    else:
        session = Session(lang=lang, synthetic=True)
        turns = ["yes", "next", "48410 cash in hand, 1590 deducted, 1095 weekly, 56940 total", "yes", "no"]
    session.start()
    seen = set()
    for answer in [*turns, None]:
        if answer is None:
            assert session.state == "final_consent"
        state = session.state
        seen.add(state)
        prompt, = session.nudge()
        assert session.state == state and session.consent is None
        assert prompt["text"] == prompt[lang]
        en = prompt["en"].lower()
        assert "are you there" not in en and "hear me" not in en
        assert "सुन रही" not in prompt["text"] and "सुन पा" not in prompt["text"]
        if state == "alone":
            assert "alone" in en
        elif state == "private":
            # Privacy can change during silence. Do not replay the sensitive question.
            assert "extra money" not in en and "yes" not in en and "stop" in en
        elif state == "final_consent":
            assert "terms" in en and "no" in en
        if answer is not None:
            session.hear(answer)
    assert {"consent", "explain", "alone", "private", "final_consent"} <= seen


def test_malayalam_report_explains_that_no_complaint_is_sent():
    session = MalayalamSession(synthetic=True)
    session.start()
    events = session.hear("പണം ചോദിച്ചു")
    response, = [event for event in events if event["type"] == "say"]
    assert "cannot send a complaint" in response["en"]
    assert "പരാതി" in response["ml"]
    assert session.consent == "not_given"


@pytest.mark.parametrize("turns, reply", [
    (0, "അതെ, തെറ്റായ നമ്പറാണ്"),
    (1, "നമ്പർ തെറ്റി"),
    (2, "ഞാൻ അവളുടെ ഭർത്താവാണ്"),
    (4, "ആൾ മാറി"),
    (8, "wrong person"),
    (9, "I'm her sister"),
    (10, "റോങ് നമ്പർ, സമ്മതിക്കുന്നു"),
])
def test_malayalam_stops_disclosures_on_wrong_recipient(turns, reply):
    session = MalayalamSession(synthetic=True)
    session.start()
    for answer in example_steps()[:turns]:
        session.hear(answer)
    events = session.hear(reply)
    assert session.done and session.consent == ("not_started" if turns == 0 else "stopped")
    assert reply not in str(events)
    assert [event["en"] for event in events if event["type"] == "say"] == ["All right, we can stop here."]
    assert any(event.get("case") == "CALLBACK" and "verify the recipient" in event["detail"]
               for event in events)
    assert not session.nudge() and not session.hear("സമ്മതിക്കുന്നു")

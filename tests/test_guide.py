"""Fictional practice questions must never start, grade or accept a loan."""
import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import examples, guide, main, voice
from app.loan import LOANS, SAMPLE_LOAN, SECOND_LOAN
from app.malayalam import example_steps
from app.record import verify_record
from app.sessions import make_session


@pytest.mark.parametrize("question,topic", [
    ("Where does the money go?", "cash"), ("Where did my money go?", "cash"), ("What are the fees?", "cash"),
    ("How much do I receive?", "cash"), ("How much cash do I get?", "cash"),
    ("कितना कटेगा", "cash"), ("हाथ में कितना मिलेगा", "cash"), ("കയ്യിൽ എത്ര കിട്ടും?", "cash"),
    ("When are the payments?", "weekly"), ("किस्त", "weekly"), ("എത്ര ആഴ്ച?", "weekly"),
    ("How much will I pay in total?", "total"), ("कुल कितना देना है?", "total"), ("ആകെ എത്ര?", "total"),
    ("What is APR?", "apr"), ("ब्याज", "apr"), ("പലിശ", "apr"),
    ("What if I miss Tuesday's installment?", "late"), ("What is the late fee?", "late"),
    ("किस्त छूट गई तो?", "late"), ("തവണ മുടങ്ങിയാൽ?", "late"), ("ഈ ആഴ്ച അടച്ചില്ലെങ്കിൽ", "late"),
    ("compare both loans", "compare"), ("Which loan is cheaper?", "compare"), ("दोनों", "compare"),
    ("രണ്ടും", "compare"), ("ആരാണ് ഏജന്റ്", "unknown"),
    ("I was threatened", "safety"), ("officer asks for extra money", "safety"), ("रिश्वत", "safety"),
    ("I agree to sign", "unknown"), ("Where should I invest?", "unknown"), ("Will I be approved?", "unknown"),
    ("Here's my PIN", "private"), ("My phone is 9876543210", "private"),
    ("Please stop!", "stop"), ("बस", "stop"), ("മതി", "stop"),
])
def test_intent_routing(question, topic):
    assert guide.intent(question) == topic


@pytest.mark.parametrize("loan", LOANS.values())
@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
def test_guide_is_separate_and_repeatable(loan, lang):
    g = guide.Guide(loan, lang)
    assert g.start()[0]["intent"] == "start"
    for q in ("fees","weekly","total","miss","compare","apr","recap","yes","I agree","no","real name 9876543210"):
        events = g.hear(q)
        assert [e["type"] for e in events] == ["guide","say"]
        assert events[0]["loan"] == loan.loan_id
        assert events[1]["text"] and events[1]["en"]
        assert "9876543210" not in json.dumps(events)
        assert g.hear("repeat") == events
        assert not g.done
    g.hear("stop")
    assert g.done and g.hear("yes") == [] and g.nudge() == [] and g.abandon("test") == []


@pytest.mark.parametrize("lang,request_line", [
    ("en","Please read my receipt"), ("en","recap"), ("hi","हिसाब सुनाओ"), ("hi","hisab sunao"),
    ("ml","ചുരുക്കം"), ("ml","കണക്ക് പറയൂ"),
])
def test_recap_waits_for_an_independent_choice(lang, request_line):
    s = make_session(lang=lang, synthetic=True)
    script = example_steps() if lang == "ml" else [step["deva"] for step in examples.scenarios()["informed_no"]["steps"]]
    s.start()
    for step in script[:-1]:
        s.hear(step)
    assert s.state == "final_consent"
    before = s.summary()
    events = s.hear(request_line)
    spoken = [e for e in events if e["type"] == "say"]
    assert len(spoken) == 2 and spoken[0]["text"] == guide.summary(SAMPLE_LOAN)[lang]
    assert not s.done and s.summary() == before
    result = s.hear(script[-1])[-1]["record"]
    assert verify_record(result) and result["consent"] == "declined"
    assert any(e["kind"] == "terms_read_back" for e in result["entries"])


@pytest.mark.parametrize("reply", ["no recap", "recap later", "I agree. Read the receipt.", "what receipt?",
                                     "recap, he took money", "വേണ്ട ചുരുക്കം", "नहीं हिसाब सुनाओ"])
def test_mixed_speech_cannot_trigger_readback(reply):
    assert not guide.recap_request(reply)


def test_guide_apis_no_secret_input_and_no_activity(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("Practice must stay out of the queue")
    monkeypatch.setattr(main.records, "add", fail)
    client = TestClient(main.app)
    examples_ = client.get("/api/guide").json()["examples"]
    for offer, loan in zip(examples_, (SAMPLE_LOAN, SECOND_LOAN), strict=True):
        assert offer["difference"] == offer["total"] - offer["cash_in_hand"]
        assert offer["fee"] + offer["insurance"] == loan.deductions
        assert loan.instalment * offer["instalments"] == offer["total"]
        assert offer["apr"] == loan.apr_percent
        body = {"loan":loan.loan_id, "lang":"en", "question":"my number 9876543210"}
        reply = client.post("/api/guide",json=body)
        assert "9876543210" not in reply.text and reply.json()["events"][0]["intent"] == "private"
        for change in ({"loan":"kfs_key"}, {"question":" "}, {"lang":"de"}, {"question":"a"*301}):
            assert client.post("/api/guide",json=body | change).status_code == 422
        assert client.post("/api/guide",json=body | {"question":"a"*16384}).status_code == 413


def test_mic_is_practice_only(monkeypatch):
    seen = []

    def build(socket, session, *args, **kwargs):
        assert kwargs["recorder"] is None
        seen.append(session)
        return None, None

    async def run(worker):
        return None

    monkeypatch.setenv("SARVAM_API_KEY", "dummy")
    monkeypatch.setattr(voice, "build_worker", build)
    monkeypatch.setattr(voice, "run_worker", run)
    client = TestClient(main.app)
    client.get("/api/status")
    for query in ("guide=1&record=1","guide=2","guide=1&lang=no"):
        with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/browser?" + query):
            pytest.fail("Should reject unsupported option")
    with client.websocket_connect("/ws/browser?guide=1&lang=ml&loan="+SECOND_LOAN.loan_id):
        pass
    g, = seen
    assert isinstance(g, guide.Guide) and g.loan is SECOND_LOAN and g.lang == "ml"
    assert g.abandon("test") == [] and g.done

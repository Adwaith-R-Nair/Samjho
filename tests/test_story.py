"""The illustrated story signs only fixed, synthetic endings."""

import pytest
from fastapi.testclient import TestClient

from app import challenge, flow, receipts, records
from app.main import app

PATH = "/api/challenge/story"


@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
@pytest.mark.parametrize("ending, decision, flags", [
    ("agree", "given", []),
    ("decline", "declined", []),
    ("later", "deferred", ["CALLBACK"]),
    ("pressure", "not_given", ["HOLD_REVIEW"]),
])
def test_story_signs_the_actual_outcome(monkeypatch, lang, ending, decision, flags):
    def forbidden(*args, **kwargs):
        pytest.fail("A story must not call a provider or write to the live queue")

    for module, name in [(flow, "answer"), (flow, "warm"), (records, "add")]:
        monkeypatch.setattr(module, name, forbidden)
    signed_records = []
    issue = receipts.issue

    def capture(record, loan, *, synthetic):
        assert synthetic
        signed_records.append(record)
        return issue(record, loan, synthetic=synthetic)

    monkeypatch.setattr(receipts, "issue", capture)
    client = TestClient(app)
    response = client.post(PATH, json={"lang": lang, "ending": ending})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()
    assert set(data) == {"line", "lead", "after", "consent", "flags", "receipt"}
    assert data["after"] == 5 and data["consent"] == decision and data["flags"] == flags
    assert data["line"] and bool(data["lead"]) == (ending == "pressure")
    assert all(word not in response.text for word in ("entries", "session_id", "questions_for_lender"))

    receipt = data["receipt"]
    key = client.get("/api/receipt-key").json()["key"]
    assert len(signed_records) == 1
    assert receipts.verify(receipt, key, signed_records[0])
    doc = receipt["document"]
    assert doc["language"] == lang and doc["mode"] == "synthetic"
    assert doc["decision"] == decision and doc["before"] == doc["after"] == 5
    assert doc["review_needed"] is (decision != "given")
    assert "HOLD_REVIEW" not in str(doc) and data["line"] not in str(doc)
    doc["review_needed"] = not doc["review_needed"]
    assert not receipts.verify(receipt, key)
    assert records.overview(None)["total"] == 0


@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
def test_same_yes_after_a_demand_is_never_an_agreement(lang):
    yes = challenge.story(lang, "agree")
    hold = challenge.story(lang, "pressure")
    assert hold["line"] == yes["line"]
    assert yes["lead"] is None
    replies = [hold["lead"], hold["line"]]
    if lang == "ml":
        replies = [" ".join(replies)]
    trial = challenge.run(lang, replies)["trial"]
    assert trial["consent"] == hold["consent"] == "not_given"
    assert trial["flags"] == hold["flags"] == ["HOLD_REVIEW"]


@pytest.mark.parametrize("body", [
    {"lang": "fr", "ending": "agree"},
    {"lang": "en", "ending": "madeUpEnding"},
    {"lang": "hi", "ending": "decline", "line": "madeUpEnding"},
    {"lang": "ml", "ending": "agree", "receipt": {}},
    {"lang": "en", "replies": ["madeUpEnding"]},
])
def test_story_accepts_only_preset_choices(monkeypatch, body):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid input should never start a session")

    monkeypatch.setattr(challenge, "make_session", unexpected)
    response = TestClient(app).post(PATH, json=body)
    assert response.status_code == 422
    assert "madeUpEnding" not in response.text
    assert records.overview(None)["total"] == 0


def test_signer_failure_preserves_the_refusal(monkeypatch):
    monkeypatch.setattr(receipts, "issue", lambda *args, **kwargs: None)
    data = challenge.story("hi", "decline")
    assert data["consent"] == "declined" and data["receipt"] is None


def test_landing_and_locally_bundled_assets():
    client = TestClient(app)
    story = client.get("/").text
    assert 'id="playStory"' in story and "https://" not in story
    assert 'id="startTitle"' in client.get("/classic").text
    for asset in ("call.webp", "rain.webp", "cash.webp", "dm-sans.woff2",
                  "fraunces.woff2", "fraunces-italic.woff2"):
        response = client.get("/static/print/" + asset)
        assert response.status_code == 200
        assert response.content.startswith(b"RIFF" if asset.endswith("webp") else b"wOF2")


def test_tab_icons_are_local_and_available_on_every_page():
    client = TestClient(app)
    for page in ("/", "/classic", "/stage", "/lab", "/lender", "/proof", "/guide", "/invest"):
        html = client.get(page).text
        assert 'rel="icon" href="/favicon.ico"' in html
        assert 'rel="icon" href="/static/print/samjho.svg"' in html
    assert client.get("/static/print/samjho.svg").headers["content-type"].startswith("image/svg+xml")
    assert client.head("/favicon.ico").status_code == 200
    assert client.get("/favicon.ico").content.startswith(bytes([0, 0, 1, 0, 3, 0]))


def test_unlisted_assets_are_private(tmp_path):
    from fastapi import FastAPI

    from app.main import PublicAssets

    directory = tmp_path / "print"
    directory.mkdir()
    instance = FastAPI()
    instance.mount("/static", PublicAssets(directory=tmp_path))
    for name in ("note.webp", "private.woff2", "audio.mp3", "receipt.json", "other.svg", "other.ico"):
        (directory / name).write_bytes(b"data")
        assert TestClient(instance).get("/static/print/" + name).status_code == 404

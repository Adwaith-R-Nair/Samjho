"""Only fixed explanations of public example statements are bundled with the guide."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import guide, main
from app.loan import LOANS, SAMPLE_LOAN, SECOND_LOAN
from scripts.build_guide_audio import prompts


def test_bundled_utterances_are_a_closed_set_of_sample_explanations():
    expected = prompts()
    present = {p.name for p in guide.CLIPS.iterdir() if p.is_file()}
    assert len(expected) == 30 and present == set(expected)
    assert [SAMPLE_LOAN.apr_percent, SECOND_LOAN.apr_percent] == [32.8, 35.0]
    for name, (lang, text) in expected.items():
        assert guide.clip_name(lang, text + " changed") != name
        assert (guide.CLIPS / name).stat().st_size > 2048


@pytest.mark.parametrize("question", ["fees", "weekly", "late", "total", "compare", "APR"])
@pytest.mark.parametrize("lang", ["en", "hi", "ml"])
@pytest.mark.parametrize("loan", LOANS.values())
def test_audio_matches_displayed_text_and_sample(lang, loan, question):
    client = TestClient(main.app)
    resp = client.post("/api/guide", json={"loan":loan.loan_id,"lang":lang,"question":question}).json()
    utterance = resp["events"][-1]["text"]
    url = resp["audio"]
    assert url == "/static/spoken/" + guide.clip_name(lang,utterance)
    audio = client.get(url)
    assert audio.status_code == 200 and audio.headers["content-type"].startswith("audio/")
    assert audio.content == (guide.CLIPS / Path(url).name).read_bytes()


def test_missing_audio_or_non_sample_response_falls_back_to_text(tmp_path, monkeypatch):
    client = TestClient(main.app)
    body = {"loan":SAMPLE_LOAN.loan_id,"lang":"en","question":"approve my loan"}
    assert client.post("/api/guide", json=body).json()["audio"] is None
    monkeypatch.setattr(main,"CLIPS",tmp_path)
    resp = client.post("/api/guide", json=body | {"question":"cash"}).json()
    assert resp["audio"] is None and "rupees" in resp["events"][-1]["text"]

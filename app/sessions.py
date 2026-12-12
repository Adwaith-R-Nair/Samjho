"""One session factory shared by typing, browser audio, phone and synthetic demos."""
from app.flow import Session
from app.loan import SAMPLE_LOAN, Loan
from app.malayalam import MalayalamSession


def make_session(loan: Loan = SAMPLE_LOAN, lang: str = "hi", recording: bool = False,
                 *, synthetic: bool = False) -> Session:
    implementation = MalayalamSession if lang == "ml" else Session
    return implementation(loan, lang=lang, recording=recording, synthetic=synthetic)

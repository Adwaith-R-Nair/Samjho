"""Parse synthetic statement fields and keep checked loans in memory for the demo."""

import re
import secrets
import threading
import unicodedata

from app.loan import LOANS, Loan, check

MAX_TYPED = 50
_typed: dict[str, Loan] = {}
_lock = threading.Lock()


def _whole(value) -> int:
    # Accept plain, Indian and international grouping. Never silently repair a misplaced comma.
    if type(value) not in (str, int):
        return 0
    text = str(value).strip()
    if not re.fullmatch(r"(?:[0-9]{1,8}|[0-9]{1,3}(?:,[0-9]{3}){1,2}|[0-9]{1,2}(?:,[0-9]{2}){1,2},[0-9]{3})", text):
        return 0
    return int(text.replace(",", ""))


def from_fields(data: dict) -> tuple[Loan | None, list[dict]]:
    loan_id = data.get("loan_id")
    lender = data.get("lender")
    if (not isinstance(loan_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,39}", loan_id)
            or loan_id.upper() in LOANS or re.search(r"\d{10}", loan_id)):
        return None, [{"code": "bad_field", "kind": "kfs",
                       "message": "Use a unique sample ID starting with a letter, such as KFS-DEMO-1."}]
    if (not isinstance(lender, str) or not 1 <= len(lender.strip()) <= 80 or
            not any(c.isalpha() for c in lender) or
            not all(c.isalpha() or unicodedata.category(c).startswith("M") or c in " .&'()-" for c in lender)):
        return None, [{"code": "bad_field", "kind": "kfs",
                       "message": "Enter a synthetic lender name using letters and spaces."}]
    net = _whole(data.get("net_disbursed"))
    apr = str(data.get("apr_percent", "")).strip()
    loan = Loan(
        loan_id=loan_id, lender=lender.strip(),
        sanctioned=_whole(data.get("sanctioned")),
        processing_fee=_whole(data.get("processing_fee")),
        insurance=_whole(data.get("insurance")),
        instalment=_whole(data.get("instalment")),
        instalments=_whole(data.get("instalments")),
        total_repayable=_whole(data.get("total_repayable")),
        frequency=str(data.get("frequency", "")).strip().lower(),
        apr_percent=float(apr) if re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,4})?", apr) else 0,
        extra={"source": "typed"},
    )
    reasons = check(loan, net)
    return (None if reasons else loan), reasons


def put(loan: Loan) -> str:
    token = "kfs_" + secrets.token_urlsafe(18)
    with _lock:
        if len(_typed) >= MAX_TYPED:
            del _typed[next(iter(_typed))]
        _typed[token] = loan
    return token


def get(key: str) -> Loan | None:
    with _lock:
        return LOANS.get(key) or _typed.get(key)


def clear() -> None:
    with _lock:
        _typed.clear()

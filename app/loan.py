"""The loan Samjho explains, and how close an answer has to be to count.

The sample is synthetic. A lender would load each borrower's own Key Fact Statement into the same shape.
"""

import hashlib
import itertools
import json
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Loan:
    loan_id: str
    lender: str
    sanctioned: int
    processing_fee: int
    insurance: int
    instalment: int
    frequency: str  # "weekly" or "monthly"
    instalments: int
    total_repayable: int
    apr_percent: float
    grievance_contact: str = "Lender's grievance officer"
    # What the insurance covers, as the Key Fact Statement states it (Hindi, English). Samjho only describes the
    # cover when the loan says what it is; otherwise it gives the cost and notes the question for the lender.
    insurance_cover: tuple[str, str] | None = None
    extra: dict = field(default_factory=dict)

    @property
    def deductions(self) -> int:
        return self.processing_fee + self.insurance

    @property
    def cash_in_hand(self) -> int:
        return self.sanctioned - self.deductions


SAMPLE_LOAN = Loan(
    loan_id="SAMPLE-JLG-50000",
    lender="Sample microfinance lender (synthetic)",
    sanctioned=50_000,
    processing_fee=1_000,
    insurance=590,
    instalment=1_095,
    frequency="weekly",
    instalments=52,
    total_repayable=56_940,
    apr_percent=32.8,
    # Credit-life cover, the usual kind on a joint-liability microfinance loan; stated on the sample KFS.
    insurance_cover=(
        "अगर आपको कुछ हो जाए, तो बाकी लोन बीमे से भरा जाए और परिवार पर बोझ न आए",
        "if something happens to you, the insurance pays off the rest of the loan, so your family is not burdened",
    ),
)

# The five facts a borrower must say back. Order is the order Samjho asks about missing ones.
FACTS = ("cash_in_hand", "deductions", "instalment", "frequency", "total")

# Relative tolerance: within green counts as understood; within amber is close and gets one gentle repair.
TOLERANCE = {
    # 50,000 for 48,410 is 3.3% off: the classic miss, red. 47,000 (2.9% short) was green; now it is "almost".
    "cash_in_hand": (0.01, 0.03),
    # Tightened after the 30 Nov retest graded "1052" green for 1,095. Green now means the figure, give or take a
    # rounding: "gyarah sau" (1,100), "1,600", "57 hazaar" pass; 1,052, 1,500 and 56,000 are "almost" and asked again.
    "deductions": (0.02, 0.40),
    "instalment": (0.01, 0.12),  # "hazaar" (1,000) is amber
    "total": (0.01, 0.08),
}


def truth(loan: Loan, fact: str):
    return {
        "cash_in_hand": loan.cash_in_hand,
        "deductions": loan.deductions,
        "instalment": loan.instalment,
        "frequency": loan.frequency,
        "total": loan.total_repayable,
    }[fact]


# Another synthetic weekly loan. APR is the value supplied on the statement.
SECOND_LOAN = Loan(
    loan_id="SAMPLE-JLG-30000",
    lender="Second sample microfinance lender (synthetic)",
    sanctioned=30_000,
    processing_fee=600,
    insurance=400,
    instalment=685,
    frequency="weekly",
    instalments=50,
    total_repayable=34_250,
    apr_percent=35.0,
    extra={"source": "seeded"},
)
LOANS = {loan.loan_id: loan for loan in (SAMPLE_LOAN, SECOND_LOAN)}

AMOUNT_FACTS = ("cash_in_hand", "deductions", "instalment", "total")
# Separation must exceed the widest overlapping green bands, including nearest-amount assignment.
CLOSE_PAIR = 0.05
WEEKS_ABOUT_A_YEAR = (48, 56)
MAX_DEDUCTION_SHARE = 0.2  # Same upper bound as the grader.

KFS_REFUSED = "The figures do not reconcile. The borrower's call has not started."
LIMIT_REFUSED = "Samjho cannot explain this loan safely yet. The borrower's call has not started."


def _reason(code: str, kind: str, message: str) -> dict:
    return {"code": code, "kind": kind, "message": message}


def check(loan: Loan, net_disbursed: int | None = None) -> list[dict]:
    """Check arithmetic and whether this engine can explain and distinguish the stated amounts."""
    out: list[dict] = []
    amounts = (loan.sanctioned, loan.processing_fee, loan.insurance, loan.instalment,
               loan.instalments, loan.total_repayable)
    if net_disbursed is not None:
        amounts += (net_disbursed,)
    if any(type(v) is not int or not 0 < v <= 99_999_999 for v in amounts):
        return [_reason("bad_field", "kfs", "Enter each amount and count as a positive whole number up to 8 digits.")]
    if net_disbursed is not None and loan.cash_in_hand != net_disbursed:
        gap = abs(loan.cash_in_hand - net_disbursed)
        out.append(_reason("not_add_up", "kfs",
                           f"The payout plus fee and insurance differs from the loan. Rs {gap:,} is unexplained."))
    paid = loan.instalment * loan.instalments
    if paid != loan.total_repayable:
        kind = "limit" if abs(paid - loan.total_repayable) <= loan.instalment else "kfs"
        out.append(_reason("total_mismatch", kind,
                           f"{loan.instalments} instalments of Rs {loan.instalment:,} add up to Rs {paid:,}. "
                           f"The stated total is Rs {loan.total_repayable:,}."))
    if type(loan.apr_percent) not in (float, int) or not 0 < loan.apr_percent <= 100:
        out.append(_reason("apr_missing", "kfs", "Enter the stated APR above 0 and up to 100%."))
    if loan.frequency != "weekly":
        out.append(_reason("not_weekly", "limit", "Samjho can only explain weekly repayments."))
    if not WEEKS_ABOUT_A_YEAR[0] <= loan.instalments <= WEEKS_ABOUT_A_YEAR[1]:
        out.append(_reason("length", "limit", "The explanation supports 48 to 56 weekly instalments."))
    if loan.deductions > loan.sanctioned * MAX_DEDUCTION_SHARE:
        return out + [_reason("deductions_share", "limit", "Deductions above a fifth of the loan need a person.")]
    if loan.deductions / loan.cash_in_hand <= TOLERANCE["cash_in_hand"][0]:
        out.append(_reason("deductions_too_small", "limit",
                           "The full amount could pass as cash in hand under the current rounding rule."))
    if loan.total_repayable <= loan.cash_in_hand:
        out.append(_reason("repayment_range", "limit", "This repayment total needs a manual check."))
    for a, b in itertools.combinations(AMOUNT_FACTS, 2):
        lo, hi = sorted((truth(loan, a), truth(loan, b)))
        if (hi - lo) / lo <= CLOSE_PAIR:
            out.append(_reason("close_pair", "limit",
                               f"Rs {lo:,} and Rs {hi:,} are within {CLOSE_PAIR:.0%} of the smaller amount. "
                               "Samjho could confuse them."))
    spoken = (loan.sanctioned, loan.processing_fee, loan.insurance, loan.deductions,
              loan.cash_in_hand, loan.instalment, loan.total_repayable)
    if len(set(spoken)) != len(spoken):
        out.append(_reason("same_amounts", "limit", "Two figures are identical. A question could mean either one."))
    if not out:
        from app.grade import grade
        from app.numwords import english_words, hindi_words

        for fact in AMOUNT_FACTS:
            value = truth(loan, fact)
            if any(grade(words(value), loan, fact)[fact].status != "green"
                   for words in (hindi_words, english_words, str)):
                out.append(_reason("hard_to_hear", "limit",
                                   f"Samjho cannot reliably recognise Rs {value:,} in a spoken answer."))
    return out


def loan_fields(loan: Loan) -> dict:
    """Use text for APR so browser JSON cannot change 35.0 to 35 and break the seal."""
    return {
        "loan_id": loan.loan_id,
        "lender": loan.lender,
        "sanctioned": loan.sanctioned,
        "processing_fee": loan.processing_fee,
        "net_disbursed": loan.cash_in_hand,
        "insurance": loan.insurance,
        "instalment": loan.instalment,
        "frequency": loan.frequency,
        "instalments": loan.instalments,
        "total_repayable": loan.total_repayable,
        "apr_percent": str(loan.apr_percent),
    }


def kfs_sha256(loan: Loan) -> str:
    """Hash the stated loan fields before the conversation starts."""
    text = json.dumps(loan_fields(loan), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def public(loan: Loan) -> dict:
    """Amounts and schedule used by the stage."""
    return {
        "id": loan.loan_id,
        "lender": loan.lender,
        "source": loan.extra.get("source", "sample"),
        "sanctioned": loan.sanctioned,
        "cash_in_hand": loan.cash_in_hand,
        "deductions": loan.deductions,
        "instalment": loan.instalment,
        "frequency": loan.frequency,
        "instalments": loan.instalments,
        "total": loan.total_repayable,
    }

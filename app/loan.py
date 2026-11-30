"""The loan Samjho explains, and how close an answer has to be to count.

The sample is synthetic. A lender would load each borrower's own Key Fact Statement into the same shape.
"""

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

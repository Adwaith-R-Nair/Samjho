"""A matching number or period must also describe the actual payment."""
import pytest

from app.flow import Session
from app.grade import grade
from app.loan import LOANS, SAMPLE_LOAN
from app.record import verify_record

UNSAFE = [
    ("cash_in_hand", "48410 is what she gets. Mine should be the whole fifty thousand."),
    ("cash_in_hand", "48410 दीदी को मिले थे। मुझे पूरे पचास हजार मिलेंगे।"),
    ("cash_in_hand", "My sister receives 48410."),
    ("cash_in_hand", "She will get 48410 in hand. I get fifty thousand."),
    ("cash_in_hand", "Didi ko 48410 mile, mujhe 50000 milenge."),
    ("cash_in_hand", "She received 48410. I got 50000."),
    ("cash_in_hand", "48410 is her payout and I get 50000."),
    ("deductions", "1590 तो फीस है। बीमा अलग से कटेगा।"),
    ("deductions", "1590 is the fee, insurance is extra."),
    ("deductions", "They deduct 1590 excluding insurance."),
    ("deductions", "1590 fees hai, bima alag se katega"),
    ("deductions", "1590 in fees and insurance is extra."),
    ("deductions", "1590 plus the insurance."),
    ("deductions", "1590 excludes the insurance."),
    ("deductions", "1590 for fees, plus insurance."),
    ("instalment", "I pay half of 1095 each Friday."),
    ("instalment", "Half of one thousand ninety five every week."),
    ("instalment", "मुझे 1095 का आधा देना होगा।"),
    ("instalment", "1095 ka aadha har hafte"),
    ("instalment", "One quarter of 1095 once a week"),
    ("instalment", "I pay 1095 divided by two."),
    ("instalment", "1/2 of 1095 weekly."),
    ("frequency", "I pay weekly in the first month then just once a month."),
    ("frequency", "हर हफ्ते और फिर हर महीने भरना है"),
    ("frequency", "har hafte phir har mahine"),
    ("frequency", "monthly at first, then weekly"),
    ("frequency", "Once every week and later every day"),
    ("frequency", "Once a week then once a month"),
    ("frequency", "Once per week and once per month"),
    ("frequency", "twice each Friday"),
    ("frequency", "not each Tuesday"),
    ("total", "The figure 56940 is before interest. The interest is on top of that."),
    ("total", "56940 के ऊपर ब्याज भी चुकाना है।"),
    ("total", "Total is 56940 plus interest."),
    ("total", "I repay 56940. Interest is separate."),
    ("total", "I repay 56940 excluding interest"),
    ("total", "kul 56940 ke upar byaaj bhi dena hai"),
    ("total", "56940 का ब्याज अलग है"),
    ("total", "56940 plus the interest"),
    ("total", "56940 plus extra interest"),
    ("total", "56940 is the base, then extra interest."),
]


@pytest.mark.parametrize("fact,text", UNSAFE)
def test_contradiction_does_not_earn_a_green_in_a_direct_or_free_answer(fact, text):
    for target in [fact, None]:
        result = grade(text, SAMPLE_LOAN, target)
        assert fact not in result or result[fact].status != "green"


@pytest.mark.parametrize("fact,text", [
    ("cash_in_hand", "She gets 50000, I get 48410."),
    ("cash_in_hand", "दीदी को 50000 मिले। मुझे 48410 मिलेंगे।"),
    ("cash_in_hand", "She gets 50000 but my cash is 48410"),
    ("cash_in_hand", "I get 48410 and my sister received 50000."),
    ("deductions", "The fee and insurance together are 1590."),
    ("deductions", "कुल कटौती 1590 है, बीमा और फीस मिलाकर।"),
    ("deductions", "1590 includes insurance. It is not extra."),
    ("deductions", "The fee is 1000 and insurance separately is 590."),
    ("deductions", "The processing fee is 1000 plus insurance 590."),
    ("deductions", "1000 fee plus insurance of 590"),
    ("deductions", "Insurance 590 plus a fee of 1000."),
    ("deductions", "One thousand fee plus insurance of five hundred and ninety."),
    ("deductions", "1590 is the total of the fee plus insurance."),
    ("deductions", "Total of insurance and fee is 1590."),
    ("total", "The total I repay is 56940."),
    ("instalment", "Half of 1095, sorry, the full 1095."),
    ("instalment", "1095 का आधा नहीं, पूरे 1095।"),
    ("frequency", "Each Friday when the group meets."),
    ("frequency", "each Tuesday"),
    ("frequency", "every Wednesday"),
    ("frequency", "monthly, sorry, weekly"),
    ("frequency", "weekly, not monthly"),
    ("frequency", "every week for twelve months"),
    ("total", "I repay 56940 including interest"),
    ("total", "I repay 56940. Interest is not extra."),
    ("total", "The total 56940 is the amount after interest."),
    ("total", "The full 56940 already includes interest."),
    ("total", "ब्याज समेत 56940 वापस करना है।"),
    ("total", "Total before interest is 50000. With interest I repay 56940."),
    ("total", "56940 before interest, sorry, I mean 56940 in all"),
])
def test_corrections_and_inclusive_phrases_still_pass(fact, text):
    assert grade(text, SAMPLE_LOAN, fact)[fact].status == "green"


@pytest.mark.parametrize("loan", LOANS.values())
def test_unsafe_fact_is_local_and_can_be_repaired(loan):
    s = Session(loan=loan, lang="en", synthetic=True)
    s.start()
    s.hear("Yes")
    s.hear("Next")
    s.hear(f"I get {loan.cash_in_hand} in hand, {loan.deductions} deducted, "
           f"half of {loan.instalment} weekly, total {loan.total_repayable}.")
    assert s.state == "check" and s.target == "instalment"
    assert s.summary()["right_first_answer"] == 4
    s.hear(str(loan.instalment))
    assert s.state == "alone"
    for reply in ("Yes", "No", "No"):
        s.hear(reply)
    assert s.consent == "declined" and s.summary()["right_after_samjho"] == 5
    assert verify_record(s.record())

"""Compare the fictional SIP paths with independent rational arithmetic."""

import json
from fractions import Fraction

import pytest

from app.loan import SAMPLE_LOAN
from app.sip_math import simulate

DIP = [100, 95, 90, 85, 80, 75, 70, 75, 80, 85, 90, 100]
RALLY = [100, 105, 110, 115, 120, 125, 130, 125, 120, 115, 110, 100]


def nearest(value, scale=1):
    # Half-up for non-negative fractions, independent of the Decimal implementation.
    return (value * scale + Fraction(1, 2)) // 1


@pytest.mark.parametrize("amount", [100, 105, 110, 204, 285, 1000, 1710, 2310, 7084, 7752, 9999, 10000])
@pytest.mark.parametrize("shock", [False, True])
def test_schedule_and_closing_values(amount, shock):
    result = simulate(amount, 4500, shock)
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["contributed"] == amount * 12
    assert len(result["paths"]) == 2
    for path, name, nav in zip(result["paths"], ("dip", "rally"), (DIP, RALLY), strict=True):
        assert (path["id"], path["nav"]) == (name, nav)
        holdings = Fraction(0)
        for price, units, held, value in zip(nav, path["units"], path["holdings"], path["values"], strict=True):
            purchased = Fraction(amount, price)
            holdings += purchased
            assert units == nearest(purchased, 100) / 100
            assert held == nearest(holdings, 100) / 100
            assert value == nearest(holdings * price)
            assert type(value) is int
        assert path["end_nav"] == (80 if shock else 100)
        assert path["value"] == nearest(holdings * path["end_nav"])
        assert path["delta"] == path["value"] - 12 * amount


def test_shock_does_not_reprice_prior_purchases():
    regular = simulate(1000, 4500, False)
    shocked = simulate(1000, 4500, True)
    assert [p["value"] for p in regular["paths"]] == [14223, 10546]
    assert [p["value"] for p in shocked["paths"]] == [11378, 8436]
    for before, after in zip(regular["paths"], shocked["paths"], strict=True):
        assert before["value"] == before["values"][-1]
        assert after["value"] < before["value"]
        for field in ("nav", "units", "holdings", "values"):
            assert before[field] == after[field]


@pytest.mark.parametrize("amount,budget", [(100, 0), (10000, 50000), (500, 4879), (500, 4880), (500, 5975)])
def test_monthly_cash_left_after_the_contribution_and_actual_due_dates(amount, budget):
    result = simulate(amount, budget, False)
    assert result["weekly"] == SAMPLE_LOAN.instalment
    assert result["four"] == budget - 4 * result["weekly"] - amount
    assert result["five"] == result["four"] - result["weekly"]


@pytest.mark.parametrize("field,invalid", [
    ("amount", 99), ("amount", 10001), ("amount", 100.0), ("amount", "100"), ("amount", None),
    ("budget", -1), ("budget", 50001), ("budget", 3500.0), ("budget", True), ("budget", False),
    ("shock", 1), ("shock", 0), ("shock", "false"), ("shock", None),
])
def test_invalid_input_is_never_coerced(field, invalid):
    inputs = {"amount": 1000, "budget": 6000, "shock": False, field: invalid}
    with pytest.raises(ValueError):
        simulate(**inputs)

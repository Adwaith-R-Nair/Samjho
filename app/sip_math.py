"""Fictional monthly purchases at fixed NAVs, with an optional drop after purchase twelve."""

from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from math import lcm

from app.loan import SAMPLE_LOAN

_PATHS = {
    "dip": (100, 95, 90, 85, 80, 75, 70, 75, 80, 85, 90, 100),
    "rally": (100, 105, 110, 115, 120, 125, 130, 125, 120, 115, 110, 100),
}


def _path(name: str, nav: tuple[int, ...], amount: int, end_nav: int) -> dict:
    # One common denominator keeps all purchases exact, including recurring
    # fractions. Rounding units before summing can move a half-rupee tie.
    scale = lcm(*nav)
    held = 0
    units, holdings, values = [], [], []

    def shown(ticks: int) -> float:
        # Round straight to the chart's precision. A second rounding could add 0.01 units.
        return float((Decimal(ticks) / scale).quantize(Decimal("0.01")))

    def rupees(price: int) -> int:
        return int((Decimal(held * price) / scale).to_integral_value())

    for price in nav:
        purchased = amount * (scale // price)
        held += purchased
        units.append(shown(purchased))
        holdings.append(shown(held))
        values.append(rupees(price))
    value = rupees(end_nav)
    return {
        "id": name, "nav": list(nav), "units": units, "holdings": holdings, "values": values,
        "end_nav": end_nav, "value": value, "delta": value - amount * len(nav),
    }


def simulate(amount: int, budget: int, shock: bool) -> dict:
    """Compare two invented paths and the cash left in four and five payment months."""
    if type(amount) is not int or not 100 <= amount <= 10_000:
        raise ValueError("Monthly contribution must be 100 to 10,000 whole rupees.")
    if type(budget) is not int or not 0 <= budget <= 50_000:
        raise ValueError("Monthly budget must be 0 to 50,000 whole rupees.")
    if type(shock) is not bool:
        raise ValueError("Shock must be true or false.")

    weekly = SAMPLE_LOAN.instalment
    with localcontext(Context(prec=40, rounding=ROUND_HALF_UP)):
        paths = [_path(name, nav, amount, 80 if shock else nav[-1]) for name, nav in _PATHS.items()]
    return {
        "contributed": 12 * amount, "paths": paths, "weekly": weekly,
        "four": budget - 4 * weekly - amount, "five": budget - 5 * weekly - amount,
    }

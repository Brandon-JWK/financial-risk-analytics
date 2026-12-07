"""Financial inputs, scenario definitions and the calculation for one month."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


CENT = Decimal("0.01")
MAX_MONEY = Decimal("999999999999.99")
BASIS_POINTS_PER_UNIT = 10_000
MONTHS_PER_YEAR = 12


def round_money(amount: Decimal) -> Decimal:
    rounded = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    return rounded.copy_abs() if rounded.is_zero() else rounded


@dataclass(frozen=True)
class FinancialRecord:
    company_id: str
    month: date
    revenue_sgd: Decimal
    operating_cost_sgd: Decimal
    debt_sgd: Decimal
    annual_rate_bps: int

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,39}", self.company_id):
            raise ValueError("company_id must use uppercase letters, digits or underscores")
        if self.month.day != 1:
            raise ValueError("month must be the first day of a calendar month")
        for field in ("revenue_sgd", "operating_cost_sgd", "debt_sgd"):
            amount = getattr(self, field)
            if not amount.is_finite() or not 0 <= amount <= MAX_MONEY:
                raise ValueError(f"{field} must be between 0 and {MAX_MONEY} SGD")
            if amount != round_money(amount):
                raise ValueError(f"{field} must be a whole number of cents")
        if type(self.annual_rate_bps) is not int or not 0 <= self.annual_rate_bps <= 10_000:
            raise ValueError("annual_rate_bps must be an integer between 0 and 10000")


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    revenue_change_pct: Decimal
    annual_rate_shock_bps: int

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", self.scenario_id):
            raise ValueError("scenario_id must use lowercase letters, digits or underscores")
        if not self.revenue_change_pct.is_finite() or not -100 <= self.revenue_change_pct <= 100:
            raise ValueError("revenue_change_pct must be between -100 and 100")
        if type(self.annual_rate_shock_bps) is not int:
            raise ValueError("annual_rate_shock_bps must be an integer")


@dataclass(frozen=True)
class ScenarioResult:
    revenue_sgd: Decimal
    annual_rate_bps: int
    interest_expense_sgd: Decimal
    pre_tax_profit_sgd: Decimal


BASELINE = Scenario("baseline", Decimal("0"), 0)
SCENARIOS = (
    BASELINE,
    Scenario("revenue_decline", Decimal("-10"), 0),
    Scenario("rate_increase", Decimal("0"), 200),
    Scenario("combined", Decimal("-10"), 200),
)


def calculate_scenario(record: FinancialRecord, scenario: Scenario) -> ScenarioResult:
    annual_rate_bps = record.annual_rate_bps + scenario.annual_rate_shock_bps
    if not 0 <= annual_rate_bps <= BASIS_POINTS_PER_UNIT:
        raise ValueError("scenario annual rate must be between 0 and 10000 basis points")

    revenue = round_money(record.revenue_sgd * (1 + scenario.revenue_change_pct / 100))
    interest = round_money(record.debt_sgd * annual_rate_bps / (BASIS_POINTS_PER_UNIT * MONTHS_PER_YEAR))
    profit = revenue - record.operating_cost_sgd - interest
    return ScenarioResult(revenue, annual_rate_bps, interest, profit)

from dataclasses import replace
from datetime import date
from decimal import Decimal
from unittest import TestCase

from financial_risk.scenarios import BASELINE, SCENARIOS, FinancialRecord, Scenario, calculate_scenario


class ScenarioTests(TestCase):
    def setUp(self) -> None:
        self.record = FinancialRecord(
            "DEMO_CO", date(2025, 1, 1), Decimal("100000"), Decimal("80000"),
            Decimal("120000"), 600,
        )

    def test_hand_calculated_baseline_and_shocks(self) -> None:
        expected = {
            "baseline": ("100000.00", 600, "600.00", "19400.00"),
            "revenue_decline": ("90000.00", 600, "600.00", "9400.00"),
            "rate_increase": ("100000.00", 800, "800.00", "19200.00"),
            "combined": ("90000.00", 800, "800.00", "9200.00"),
        }
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario.scenario_id):
                revenue, rate, interest, profit = expected[scenario.scenario_id]
                result = calculate_scenario(self.record, scenario)
                self.assertEqual(result.revenue_sgd, Decimal(revenue))
                self.assertEqual(result.annual_rate_bps, rate)
                self.assertEqual(result.interest_expense_sgd, Decimal(interest))
                self.assertEqual(result.pre_tax_profit_sgd, Decimal(profit))

    def test_zero_shock_equals_baseline(self) -> None:
        no_change = Scenario("no_change", Decimal("0"), 0)
        self.assertEqual(calculate_scenario(self.record, no_change), calculate_scenario(self.record, BASELINE))

    def test_interest_rounds_half_a_cent_up(self) -> None:
        record = replace(self.record, debt_sgd=Decimal("1.00"))
        self.assertEqual(calculate_scenario(record, BASELINE).interest_expense_sgd, Decimal("0.01"))

    def test_zero_revenue_and_zero_debt_are_valid(self) -> None:
        record = replace(self.record, debt_sgd=Decimal("0"))
        scenario = Scenario("revenue_loss", Decimal("-100"), 0)
        result = calculate_scenario(record, scenario)
        self.assertEqual(result.revenue_sgd, Decimal("0"))
        self.assertEqual(result.interest_expense_sgd, Decimal("0"))
        self.assertEqual(result.pre_tax_profit_sgd, Decimal("-80000"))

    def test_invalid_shocks_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "revenue_change_pct"):
            Scenario("invalid", Decimal("-101"), 0)
        with self.assertRaisesRegex(ValueError, "annual_rate_shock_bps"):
            Scenario("invalid", Decimal("0"), 2.5)
        for rate_shock in (-601, 9401):
            with self.subTest(rate_shock=rate_shock), self.assertRaisesRegex(ValueError, "scenario annual rate"):
                calculate_scenario(self.record, Scenario("invalid", Decimal("0"), rate_shock))

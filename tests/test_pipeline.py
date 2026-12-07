import csv
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from financial_risk.csv_io import load_financials


HEADER = "company_id,month,revenue_sgd,operating_cost_sgd,debt_sgd,annual_rate_bps\n"
DEMO_ROW = "DEMO_CO,2025-01-01,100000.00,80000.00,120000.00,600\n"
PROJECT_DIR = Path(__file__).resolve().parents[1]


class PipelineTests(TestCase):
    def setUp(self) -> None:
        self.scratch = Path(self.enterContext(TemporaryDirectory()))
        self.input_file = self.scratch / "input.csv"

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", "-m", "financial_risk", *arguments],
            cwd=PROJECT_DIR,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def test_seeded_cli_is_reproducible_and_results_reconcile(self) -> None:
        first_run = self.scratch / "first"
        second_run = self.scratch / "second"
        for folder in (first_run, second_run):
            command = self.run_cli("--seed", "42", "--output-dir", str(folder))
            self.assertEqual(command.returncode, 0, command.stderr)

        for filename in ("financials.csv", "scenario_results.csv"):
            self.assertEqual((first_run / filename).read_bytes(), (second_run / filename).read_bytes())

        records = load_financials(first_run / "financials.csv")
        self.assertEqual(len(records), 36)
        with (first_run / "scenario_results.csv").open(encoding="utf-8", newline="") as result_file:
            rows = list(csv.DictReader(result_file))
        keys = {(row["company_id"], row["month"], row["scenario_id"]) for row in rows}
        self.assertEqual(len(rows), 144)
        self.assertEqual(len(keys), 144)
        for row in rows:
            baseline_profit = Decimal(row["baseline_pre_tax_profit_sgd"])
            scenario_profit = Decimal(row["scenario_pre_tax_profit_sgd"])
            self.assertEqual(Decimal(row["profit_delta_sgd"]), scenario_profit - baseline_profit)
            if row["scenario_id"] == "baseline":
                self.assertEqual(scenario_profit, baseline_profit)

    def test_cli_imports_the_known_case_and_preserves_existing_runs(self) -> None:
        self.input_file.write_text(HEADER + DEMO_ROW, encoding="utf-8")
        output = self.scratch / "run"
        arguments = ("--input", str(self.input_file), "--output-dir", str(output))
        first_run = self.run_cli(*arguments)
        self.assertEqual(first_run.returncode, 0, first_run.stderr)
        result_path = output / "scenario_results.csv"
        with result_path.open(encoding="utf-8", newline="") as result_file:
            results = {row["scenario_id"]: row for row in csv.DictReader(result_file)}
        self.assertEqual(results["combined"]["scenario_pre_tax_profit_sgd"], "9200.00")
        self.assertEqual(results["combined"]["profit_delta_sgd"], "-10200.00")

        before_retry = result_path.read_bytes()
        retry = self.run_cli(*arguments)
        self.assertNotEqual(retry.returncode, 0)
        self.assertIn("already exists", retry.stderr)
        self.assertEqual(result_path.read_bytes(), before_retry)

    def test_failed_run_does_not_leave_partial_csvs(self) -> None:
        self.input_file.write_text(HEADER + DEMO_ROW.replace("600\n", "9900\n"), encoding="utf-8")
        output = self.scratch / "run"
        command = self.run_cli("--input", str(self.input_file), "--output-dir", str(output))
        self.assertNotEqual(command.returncode, 0)
        self.assertIn("scenario annual rate", command.stderr)
        self.assertEqual(set(self.scratch.iterdir()), {self.input_file})

    def test_invalid_input_rows_include_a_line_number(self) -> None:
        invalid_cases = (
            (DEMO_ROW.replace("100000.00", ""), 2, "revenue_sgd is required"),
            (DEMO_ROW + DEMO_ROW, 3, "duplicate company-month"),
            (DEMO_ROW.replace(",600\n", ",6.0\n"), 2, "annual_rate_bps must be a whole number"),
            (DEMO_ROW.replace("100000.00", "NaN"), 2, "revenue_sgd must be between"),
            (DEMO_ROW.replace("100000.00", "100000.001"), 2, "revenue_sgd must be a whole number of cents"),
            (DEMO_ROW.replace("2025-01-01", "2025-01-02"), 2, "month must be the first day"),
        )
        for rows, line, expected in invalid_cases:
            with self.subTest(rows=rows):
                self.input_file.write_text(HEADER + rows, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"CSV line {line}: {expected}"):
                    load_financials(self.input_file)

    def test_empty_and_wrong_unit_schema_are_rejected(self) -> None:
        self.input_file.write_text(HEADER, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "at least one"):
            load_financials(self.input_file)
        self.input_file.write_text(HEADER.replace("_sgd", "_usd") + DEMO_ROW, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "expected CSV columns"):
            load_financials(self.input_file)

"""Validate company-month CSVs and write comparable scenario results."""

import csv
from collections.abc import Iterable, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

from .scenarios import BASELINE, SCENARIOS, FinancialRecord, calculate_scenario, round_money


FINANCIAL_COLUMNS = (
    "company_id", "month", "revenue_sgd", "operating_cost_sgd", "debt_sgd", "annual_rate_bps",
)
RESULT_COLUMNS = FINANCIAL_COLUMNS + (
    "scenario_id",
    "revenue_change_pct",
    "annual_rate_shock_bps",
    "scenario_revenue_sgd",
    "scenario_annual_rate_bps",
    "baseline_interest_expense_sgd",
    "scenario_interest_expense_sgd",
    "baseline_pre_tax_profit_sgd",
    "scenario_pre_tax_profit_sgd",
    "profit_delta_sgd",
)


def load_financials(path: Path) -> list[FinancialRecord]:
    records = []
    seen_keys = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if reader.fieldnames is None or sorted(reader.fieldnames) != sorted(FINANCIAL_COLUMNS):
            raise ValueError(f"expected CSV columns {', '.join(FINANCIAL_COLUMNS)}")

        for row in reader:
            try:
                if None in row:
                    raise ValueError("unexpected extra fields")
                values = {name: (row[name] or "").strip() for name in FINANCIAL_COLUMNS}
                missing = next((name for name, value in values.items() if not value), None)
                if missing:
                    raise ValueError(f"{missing} is required")
                month = date.fromisoformat(values["month"])
                if values["month"] != month.isoformat():
                    raise ValueError("month must use YYYY-MM-DD")
                if not values["annual_rate_bps"].isdecimal():
                    raise ValueError("annual_rate_bps must be a whole number of basis points")
                record = FinancialRecord(
                    values["company_id"],
                    month,
                    Decimal(values["revenue_sgd"]),
                    Decimal(values["operating_cost_sgd"]),
                    Decimal(values["debt_sgd"]),
                    int(values["annual_rate_bps"]),
                )
                key = (record.company_id, record.month)
                if key in seen_keys:
                    raise ValueError(f"duplicate company-month {record.company_id} {record.month.isoformat()}")
            except InvalidOperation:
                raise ValueError(f"CSV line {reader.line_num}: expected decimal SGD amounts") from None
            except ValueError as error:
                raise ValueError(f"CSV line {reader.line_num}: {error}") from error
            seen_keys.add(key)
            records.append(record)

    if not records:
        raise ValueError("CSV must contain at least one company-month")
    return records


def financial_row(record: FinancialRecord) -> tuple[str, str, str, str, str, int]:
    return (
        record.company_id,
        record.month.isoformat(),
        format(round_money(record.revenue_sgd), ".2f"),
        format(round_money(record.operating_cost_sgd), ".2f"),
        format(round_money(record.debt_sgd), ".2f"),
        record.annual_rate_bps,
    )


def scenario_rows(records: Sequence[FinancialRecord]) -> Iterable[tuple[object, ...]]:
    for record in records:
        inputs = financial_row(record)
        baseline = calculate_scenario(record, BASELINE)
        for scenario in SCENARIOS:
            try:
                result = baseline if scenario is BASELINE else calculate_scenario(record, scenario)
            except ValueError as error:
                raise ValueError(f"{record.company_id}/{record.month}/{scenario.scenario_id}: {error}") from error
            yield inputs + (
                scenario.scenario_id,
                scenario.revenue_change_pct,
                scenario.annual_rate_shock_bps,
                format(result.revenue_sgd, ".2f"),
                result.annual_rate_bps,
                format(baseline.interest_expense_sgd, ".2f"),
                format(result.interest_expense_sgd, ".2f"),
                format(baseline.pre_tax_profit_sgd, ".2f"),
                format(result.pre_tax_profit_sgd, ".2f"),
                format(result.pre_tax_profit_sgd - baseline.pre_tax_profit_sgd, ".2f"),
            )


def _write_csv(path: Path, columns: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.writer(destination, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def write_run(
    output_dir: Path,
    records: Sequence[FinancialRecord],
    results: Iterable[Sequence[object]] | None = None,
) -> None:
    if output_dir.exists() or output_dir.is_symlink():
        raise ValueError(f"output path already exists: {output_dir}")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".financial-risk-", dir=output_dir.parent) as temporary_dir:
        staged_output = Path(temporary_dir) / "run"
        staged_output.mkdir()
        _write_csv(staged_output / "financials.csv", FINANCIAL_COLUMNS, map(financial_row, records))
        _write_csv(
            staged_output / "scenario_results.csv", RESULT_COLUMNS, scenario_rows(records) if results is None else results,
        )
        staged_output.rename(output_dir)

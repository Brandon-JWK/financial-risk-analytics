"""Evaluate a grid of revenue and rate shocks over selected company-months."""

import argparse
import csv
from collections.abc import Iterable, Sequence
from decimal import Decimal, InvalidOperation
from itertools import product
from pathlib import Path

from .csv_io import load_financials
from .scenarios import BASELINE, FinancialRecord, Scenario, calculate_scenario


REVENUE_SHOCKS = tuple(map(Decimal, ("-25", "-15", "-10", "-5", "0", "5")))
RATE_SHOCKS = (-200, 0, 100, 200, 400)
FIELDS = (
    "revenue_change_pct", "annual_rate_shock_bps", "observations", "baseline_profit_sgd",
    "scenario_profit_sgd", "profit_delta_sgd", "loss_making_observations",
)


def sensitivity_grid(
    records: Sequence[FinancialRecord], revenue_changes: Iterable[Decimal], rate_changes: Iterable[int],
) -> list[tuple]:
    if not records:
        raise ValueError("the selected company and month have no data")
    baseline = sum(calculate_scenario(record, BASELINE).pre_tax_profit_sgd for record in records)
    output = []
    for revenue, rate in product(dict.fromkeys(revenue_changes), dict.fromkeys(rate_changes)):
        scenario = Scenario("sensitivity", revenue, rate)
        profits = []
        for record in records:
            try:
                profits.append(calculate_scenario(record, scenario).pre_tax_profit_sgd)
            except ValueError as error:
                raise ValueError(f"shock {revenue}% / {rate} bp for {record.company_id} {record.month}: {error}") from error
        scenario_total = sum(profits)
        output.append((
            revenue, rate, len(records), format(baseline, ".2f"), format(scenario_total, ".2f"),
            format(scenario_total - baseline, ".2f"), sum(profit < 0 for profit in profits),
        ))
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--company", help="limit the grid to one fictional company ID")
    parser.add_argument("--month", help="limit the grid to one month in YYYY-MM format")
    parser.add_argument("--revenue-pct", type=Decimal, action="append", help="repeat for each revenue percentage change")
    parser.add_argument("--rate-bps", type=int, action="append", help="repeat for each annual rate change")
    args = parser.parse_args()
    try:
        records = [
            record for record in load_financials(args.input)
            if (args.company is None or record.company_id == args.company)
            and (args.month is None or record.month.isoformat()[:7] == args.month)
        ]
        rows = sensitivity_grid(records, args.revenue_pct or REVENUE_SHOCKS, args.rate_bps or RATE_SHOCKS)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="") as destination:
            writer = csv.writer(destination, lineterminator="\n")
            writer.writerow(FIELDS)
            writer.writerows(rows)
    except (OSError, ValueError, InvalidOperation, csv.Error) as error:
        parser.exit(1, f"Sensitivity analysis failed: {error}\n")
    print(f"Wrote {len(rows)} shock combinations to {args.output}.")


if __name__ == "__main__":
    main()

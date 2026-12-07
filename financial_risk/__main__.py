"""Run the scenario analysis from PowerShell or another local shell."""

import argparse
import csv
from pathlib import Path

from .csv_io import load_financials, write_run
from .generate_data import DEFAULT_SEED, generate_financials
from .scenarios import SCENARIOS


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare financial scenarios using synthetic company data.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--seed", type=int, default=DEFAULT_SEED, help="seed for generated data (default: 42)")
    source.add_argument("--input", type=Path, help="read an existing synthetic financials CSV")
    parser.add_argument("--output-dir", type=Path, default=Path("data/demo"), help="new folder for the CSVs")
    args = parser.parse_args()

    try:
        records = load_financials(args.input) if args.input is not None else generate_financials(args.seed)
        write_run(args.output_dir, records)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Scenario analysis failed: {error}\n")

    print(f"Wrote {len(records)} company-months and {len(records) * len(SCENARIOS)} scenario results to {args.output_dir}")


if __name__ == "__main__":
    main()

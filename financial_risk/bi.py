"""Build local BI artifacts from a reconciled scenario export."""

import argparse
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory

from .csv_io import RESULT_COLUMNS, load_financials, scenario_rows
from .powerbi import write_project
from .scenarios import FinancialRecord
from .tableau import write_workbook


def verified_run(run_dir: Path) -> tuple[list[FinancialRecord], bytes]:
    data = (run_dir / "scenario_results.csv").read_bytes()
    records = load_financials(run_dir / "financials.csv")
    with io.StringIO(data.decode("utf-8-sig"), newline="") as source:
        reader = csv.reader(source, strict=True)
        if next(reader, []) != list(RESULT_COLUMNS):
            raise ValueError("scenario_results.csv does not have the expected columns")
        expected = [tuple(map(str, row)) for row in scenario_rows(records)]
        actual = [tuple(row) for row in reader]
    if actual != expected:
        raise ValueError("the scenario export disagrees with the calculator")
    return records, data


def verified_snapshot(run_dir: Path) -> bytes:
    return verified_run(run_dir)[1]


def build_reports(run_dir: Path, output_dir: Path) -> None:
    if output_dir.exists() or output_dir.is_symlink():
        raise ValueError(f"output path already exists: {output_dir}")
    data = verified_snapshot(run_dir)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".reports-", dir=output_dir.parent) as temporary:
        candidate = Path(temporary) / "reports"
        candidate.mkdir()
        write_workbook(candidate / "Financial Risk.twbx", data)
        write_project(candidate / "PowerBI", data)
        candidate.rename(output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        build_reports(args.run_dir, args.output_dir)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"BI generation failed: {error}\n")
    print(f"Tableau and Power BI reports saved to {args.output_dir}.")


if __name__ == "__main__":
    main()

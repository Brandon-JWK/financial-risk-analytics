"""Fetch observed Singapore CPI for historical context from data.gov.sg."""

import argparse
import csv
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


SOURCE = "d_bdaff844e3ef89d39fceb962ff8f0791"
ENDPOINT = "https://data.gov.sg/api/action/datastore_search"
MONTH_LABELS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FIELDS = ("month", "cpi_index_2024_base", "source_dataset")


def parse_year(payload: dict, year: int) -> list[tuple[str, Decimal, str]]:
    try:
        rows = payload["result"]["records"]
        matches = [row for row in rows if row.get("DataSeries") == "All Items"]
        if payload["success"] is not True or len(matches) != 1:
            raise ValueError("expected exactly one All Items CPI series")
    except (TypeError, KeyError, AttributeError) as error:
        raise ValueError("unexpected CPI API response structure") from error

    series = matches[0]
    points = []
    for number, label in enumerate(MONTH_LABELS, start=1):
        month = f"{year:04d}-{number:02d}-01"
        try:
            point = Decimal(str(series[f"{year}{label}"]))
            if not point.is_finite() or point <= 0:
                raise ValueError("CPI must be positive and finite")
        except (InvalidOperation, KeyError, ValueError) as error:
            raise ValueError(f"missing or invalid CPI for {month}") from error
        points.append((month, point, SOURCE))
    return points


def fetch_year(year: int) -> list[tuple[str, Decimal, str]]:
    query = urlencode({"resource_id": SOURCE, "limit": 2, "filters": json.dumps({"DataSeries": "All Items"})})
    with urlopen(f"{ENDPOINT}?{query}", timeout=25) as response:
        payload = json.load(response)
    return parse_year(payload, year)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh path for a new CPI extract")
    try:
        rows = fetch_year(args.year)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="") as destination:
            writer = csv.writer(destination, lineterminator="\n")
            writer.writerow(FIELDS)
            writer.writerows(rows)
    except (OSError, ValueError) as error:
        parser.exit(1, f"CPI retrieval failed: {error}\n")
    print(f"Wrote {len(rows)} observed CPI values to {args.output}.")


if __name__ == "__main__":
    main()

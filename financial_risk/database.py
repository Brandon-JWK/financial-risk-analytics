"""Load a reproducible run, reconcile it against SQL and export it."""

import argparse
import csv
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import psycopg
from psycopg import sql

from .csv_io import FINANCIAL_COLUMNS, RESULT_COLUMNS, financial_row, load_financials, scenario_rows, write_run
from .local_postgres import connect
from .scenarios import SCENARIOS, FinancialRecord


MODEL_VERSION = "1"


def _columns(columns: Sequence[str]) -> sql.Composed:
    return sql.SQL(", ").join(map(sql.Identifier, columns))


def _read_results(connection: psycopg.Connection, run_id: str) -> list[tuple]:
    query = sql.SQL(
        "SELECT {} FROM finrisk.scenario_results WHERE run_id = %s ORDER BY company_id, month, position"
    ).format(_columns(RESULT_COLUMNS))
    return connection.execute(query, (run_id,)).fetchall()


def _csv_cells(rows: Sequence[tuple]) -> list[tuple[str, ...]]:
    return [tuple(str(value) for value in row) for row in rows]


def load_run(connection: psycopg.Connection, records: Sequence[FinancialRecord]) -> tuple[str, bool]:
    if not records:
        raise ValueError("a run must contain at least one company-month")
    ordered_records = sorted(records, key=lambda record: (record.company_id, record.month))
    inputs = list(map(financial_row, ordered_records))
    scenarios = [
        (scenario.scenario_id, position, str(scenario.revenue_change_pct), scenario.annual_rate_shock_bps)
        for position, scenario in enumerate(SCENARIOS)
    ]
    payload = json.dumps([MODEL_VERSION, inputs, scenarios], separators=(",", ":")).encode("utf-8")
    run_id = hashlib.sha256(payload).hexdigest()
    expected = _csv_cells(list(scenario_rows(ordered_records)))

    with connection.transaction(), connection.cursor() as cursor:
        inserted = cursor.execute(
            "INSERT INTO finrisk.runs (run_id, model_version) VALUES (%s, %s)"
            " ON CONFLICT (run_id) DO NOTHING RETURNING run_id",
            (run_id, MODEL_VERSION),
        ).fetchone() is not None
        if inserted:
            cursor.executemany(
                "INSERT INTO finrisk.financials VALUES (%s, %s, %s, %s, %s, %s, %s)",
                [(run_id, *row) for row in inputs],
            )
            cursor.executemany(
                "INSERT INTO finrisk.scenarios VALUES (%s, %s, %s, %s, %s)",
                [(run_id, *row) for row in scenarios],
            )
        actual = _csv_cells(_read_results(connection, run_id))
        if actual != expected:
            raise ValueError("PostgreSQL output disagrees with Python. The import transaction was rolled back.")
    return run_id, inserted


def export_run(connection: psycopg.Connection, run_id: str, output_dir: Path) -> int:
    with connection.transaction():
        if run_id == "latest":
            row = connection.execute("SELECT run_id FROM finrisk.runs ORDER BY created_at DESC, run_id DESC LIMIT 1").fetchone()
            if row is None:
                raise ValueError("the database has no saved runs")
            run_id = row[0]
        query = sql.SQL(
            "SELECT {} FROM finrisk.financials WHERE run_id = %s ORDER BY company_id, month"
        ).format(_columns(FINANCIAL_COLUMNS))
        records = [FinancialRecord(*row) for row in connection.execute(query, (run_id,))]
        if not records:
            raise ValueError("the requested run was not found")
        results = _read_results(connection, run_id)
    write_run(output_dir, records, results)
    return len(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser("load", help="validate a financials CSV and load one run")
    load.add_argument("--input", type=Path, required=True)
    load.add_argument("--print-id", action="store_true", help="print only the reconciled run ID for scripts")
    export = commands.add_parser("export", help="export a stored run to a new directory")
    export.add_argument("--run", default="latest")
    export.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "load":
            records = load_financials(args.input)
            with connect() as connection:
                run_id, inserted = load_run(connection, records)
            if args.print_id:
                print(run_id)
            else:
                status = "Loaded" if inserted else "Already present"
                print(f"{status} {run_id} ({len(records) * len(SCENARIOS)} rows reconciled with Python).")
        else:
            with connect() as connection:
                count = export_run(connection, args.run, args.output_dir)
            print(f"Exported {count} PostgreSQL results to {args.output_dir}.")
    except psycopg.Error as error:
        state = error.sqlstate or "connection error"
        parser.exit(1, f"Database operation failed ({state}). Check the local project's database status.\n")
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Database operation failed: {error}\n")


if __name__ == "__main__":
    main()

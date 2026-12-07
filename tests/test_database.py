from dataclasses import replace
from datetime import date
from decimal import Decimal
import os

import pytest


psycopg = pytest.importorskip("psycopg")
from financial_risk import database
from financial_risk.csv_io import write_run
from financial_risk.local_postgres import connect
from financial_risk.scenarios import FinancialRecord


pytestmark = pytest.mark.skipif(
    os.environ.get("FINRISK_TEST_POSTGRES") != "1",
    reason="set FINRISK_TEST_POSTGRES=1 after starting the project PostgreSQL cluster",
)


@pytest.fixture
def connection():
    with connect() as active, active.transaction(force_rollback=True):
        yield active


@pytest.fixture
def example():
    return FinancialRecord(
        "DB_TEST_A", date(2025, 1, 1), Decimal("100000.00"), Decimal("80000.00"),
        Decimal("120000.00"), 600,
    )


def test_import_is_idempotent_and_export_reconciles(connection, example, tmp_path):
    later = replace(example, month=date(2025, 2, 1), debt_sgd=Decimal("999999999999.99"))
    run_id, inserted = database.load_run(connection, [later, example])
    assert inserted
    assert database.load_run(connection, [example, later]) == (run_id, False)

    export = tmp_path / "sql"
    expected = tmp_path / "python"
    assert database.export_run(connection, run_id, export) == 8
    write_run(expected, [example, later])
    for filename in ("financials.csv", "scenario_results.csv"):
        assert (export / filename).read_bytes() == (expected / filename).read_bytes()


def test_duplicate_financials_rollback_the_run(connection, example):
    before = connection.execute("SELECT count(*) FROM finrisk.runs").fetchone()
    with pytest.raises(psycopg.errors.UniqueViolation):
        database.load_run(connection, [example, example])
    assert connection.execute("SELECT count(*) FROM finrisk.runs").fetchone() == before


def test_disagreement_rolls_back_inserts(connection, example, monkeypatch):
    before = connection.execute("SELECT count(*) FROM finrisk.runs").fetchone()
    monkeypatch.setattr(database, "scenario_rows", lambda _: [("unexpected",)])
    with pytest.raises(ValueError, match="disagrees with Python"):
        database.load_run(connection, [example])
    assert connection.execute("SELECT count(*) FROM finrisk.runs").fetchone() == before


def test_writer_has_no_update_or_delete_privileges(connection):
    allowed = connection.execute(
        "SELECT has_table_privilege(current_user, 'finrisk.runs', 'INSERT'), "
        "has_table_privilege(current_user, 'finrisk.runs', 'UPDATE'), "
        "has_table_privilege(current_user, 'finrisk.runs', 'DELETE')"
    ).fetchone()
    assert allowed == (True, False, False)

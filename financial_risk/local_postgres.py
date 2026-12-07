"""Start a dedicated development cluster with the installed PostgreSQL tools."""

import argparse
import json
import os
import secrets
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from psycopg import sql


HOST = "127.0.0.1"
PORT = 55432
DATABASE = "finrisk"
ADMIN = "finrisk_admin"
WRITER = "finrisk_writer"
ROOT = Path(__file__).resolve().parents[1]


def state_dir() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "BrandonPortfolio" / "FinancialRisk"


def _settings() -> dict[str, str]:
    return json.loads((state_dir() / "local-settings.json").read_text(encoding="utf-8"))


def connect() -> psycopg.Connection:
    if "FINRISK_DATABASE_URL" in os.environ:
        return psycopg.connect(os.environ["FINRISK_DATABASE_URL"], connect_timeout=5)
    try:
        password = _settings()["writer"]
    except FileNotFoundError:
        raise ValueError("start the portfolio database with python -m financial_risk.local_postgres start") from None
    return _connect(WRITER, password, DATABASE)


def _connect(user: str, password: str, database: str, **options: object) -> psycopg.Connection:
    return psycopg.connect(
        host=HOST, port=PORT, user=user, password=password, dbname=database, connect_timeout=5, **options,
    )


def _tool(name: str) -> Path:
    bin_dir = Path(os.environ.get("FINRISK_PG_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
    path = bin_dir / f"{name}.exe"
    if not path.is_file():
        raise ValueError(f"{path} is missing. Set FINRISK_PG_BIN to your PostgreSQL bin directory.")
    return path


def _pg_ctl(action: str, *arguments: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_tool("pg_ctl"), action, "-D", state_dir() / "cluster", *arguments],
        check=check, timeout=45,
    )


def _provision(settings: dict[str, str]) -> None:
    with _connect(ADMIN, settings["admin"], "postgres", autocommit=True) as admin:
        if admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (WRITER,)).fetchone() is None:
            admin.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(WRITER), sql.Literal(settings["writer"]))
            )
        if admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE,)).fetchone() is None:
            admin.execute("CREATE DATABASE finrisk")
        admin.execute("REVOKE CONNECT ON DATABASE finrisk FROM PUBLIC")
        admin.execute("GRANT CONNECT ON DATABASE finrisk TO finrisk_writer")
    with _connect(ADMIN, settings["admin"], DATABASE) as admin:
        admin.execute((ROOT / "sql" / "001_initial.sql").read_text(encoding="utf-8"))
        admin.execute("GRANT USAGE ON SCHEMA finrisk TO finrisk_writer")
        admin.execute("GRANT SELECT, INSERT ON finrisk.runs, finrisk.financials, finrisk.scenarios TO finrisk_writer")
        admin.execute("GRANT SELECT ON finrisk.scenario_results TO finrisk_writer")


def start() -> None:
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    settings_path = directory / "local-settings.json"
    if not settings_path.exists():
        with settings_path.open("x", encoding="utf-8") as destination:
            json.dump({"admin": secrets.token_urlsafe(32), "writer": secrets.token_urlsafe(32)}, destination)
    settings = _settings()
    if not (directory / "cluster" / "PG_VERSION").is_file():
        with TemporaryDirectory(dir=directory) as scratch:
            password_file = Path(scratch) / "init-password"
            password_file.write_text(settings["admin"] + "\n", encoding="utf-8")
            subprocess.run(
                [_tool("initdb"), "-D", directory / "cluster", "--encoding=UTF8", "--locale=C",
                 "--auth=scram-sha-256", "--username", ADMIN, "--pwfile", password_file],
                check=True, timeout=60,
            )
    status = subprocess.run(
        [_tool("pg_ctl"), "status", "-D", directory / "cluster"],
        stdout=subprocess.DEVNULL, check=False, timeout=15,
    )
    if status.returncode != 0:
        _pg_ctl("start", "-w", "-l", str(directory / "server.log"), "-o", f"-h {HOST} -p {PORT}")
    _provision(settings)
    print(f"Project PostgreSQL is ready at {HOST}:{PORT}/{DATABASE}.")


def pgadmin_config() -> Path:
    directory = state_dir()
    passfile = directory / "pgadmin-writer.pgpass"
    password = _settings()["writer"]
    passfile.write_text(f"{HOST}:{PORT}:{DATABASE}:{WRITER}:{password}\n", encoding="ascii")
    registration = directory / "pgadmin-server.json"
    config = {
        "Name": "Financial Risk (local)", "Group": "Portfolio", "Host": HOST, "Port": PORT,
        "MaintenanceDB": DATABASE, "Username": WRITER, "SSLMode": "prefer",
        "ConnectionParameters": {"sslmode": "prefer", "passfile": str(passfile)},
    }
    registration.write_text(json.dumps({"Servers": {"1": config}}, indent=2) + "\n", encoding="utf-8")
    return registration


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status", "stop", "pgadmin-config"))
    args = parser.parse_args()
    try:
        if args.action == "start":
            start()
        elif args.action == "status":
            parser.exit(_pg_ctl("status", check=False).returncode)
        elif args.action == "pgadmin-config":
            print(f"Import this registration in pgAdmin: {pgadmin_config()}")
        else:
            _pg_ctl("stop", "-m", "fast", "-w")
    except psycopg.Error:
        parser.exit(1, "Project cluster provisioning failed. Check the local server log.\n")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Project cluster setup failed: {error}\n")


if __name__ == "__main__":
    main()

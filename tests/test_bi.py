import csv
import hashlib
import io
import json
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from financial_risk.bi import build_reports
from financial_risk.csv_io import write_run
from financial_risk.generate_data import generate_financials
from financial_risk.powerbi import COLUMNS
from financial_risk.preview import build_preview


def test_both_reports_use_the_verified_export(tmp_path):
    run = tmp_path / "run"
    reports = tmp_path / "reports"
    write_run(run, generate_financials(42))
    expected = (run / "scenario_results.csv").read_bytes()
    build_reports(run, reports)

    with ZipFile(reports / "Financial Risk.twbx") as package:
        assert package.read("Data/scenario_results.csv") == expected
        workbook = ET.fromstring(package.read("Financial Risk.twb"))
    assert len(workbook.findall("./worksheets/worksheet")) == 3
    assert len(workbook.findall(".//zone[@type-v2='filter']")) == 3
    assert workbook.find(".//zone[@type-v2='color']") is not None
    aliases = workbook.findall("./datasources/datasource/column/aliases/alias")
    assert {alias.attrib["value"] for alias in aliases} == {
        "Baseline", "Revenue decline", "Rate increase", "Combined shock",
    }

    powerbi = reports / "PowerBI"
    table = (powerbi / "Risk.SemanticModel/definition/tables/Results.tmdl").read_text(encoding="utf-8")
    assert f"SnapshotSHA256 = {hashlib.sha256(expected).hexdigest()}" in table
    model_rows = [
        next(csv.reader([line.strip().strip(",").strip("{} ")], skipinitialspace=True))
        for line in table.splitlines() if line.lstrip().startswith('{ "')
    ]
    source_rows = csv.DictReader(io.StringIO(expected.decode("utf-8")))
    assert model_rows == [[row[source] for source, _, _ in COLUMNS.values()] for row in source_rows]
    visuals = [json.loads(path.read_text(encoding="utf-8")) for path in powerbi.rglob("visual.json")]
    assert sorted(item["visual"]["visualType"] for item in visuals) == [
        "clusteredBarChart", "lineChart", "slicer", "slicer", "slicer", "tableEx", "textbox",
    ]
    assert "REMOVEFILTERS(Results[Scenario label], Results[Scenario order])" in table


def test_bi_build_rejects_a_changed_export(tmp_path):
    run = tmp_path / "run"
    reports = tmp_path / "reports"
    write_run(run, generate_financials(42))
    export = run / "scenario_results.csv"
    rows = export.read_text(encoding="utf-8").splitlines()
    export.write_text("\n".join(rows[:-1]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="disagrees with the calculator"):
        build_reports(run, reports)
    assert not reports.exists()


def test_offline_preview_contains_reconciled_totals(tmp_path):
    run = tmp_path / "run"
    demo = tmp_path / "demo"
    write_run(run, generate_financials(42))
    build_preview(run, demo)
    html = (demo / "index.html").read_text(encoding="utf-8")
    data = re.search(r'id="snapshot">(.*?)</script>', html)
    assert data is not None
    assert len(json.loads(data[1])["rows"]) == 144
    with (demo / "scenario_totals.csv").open(encoding="utf-8", newline="") as source:
        totals = {row["scenario_id"]: row for row in csv.DictReader(source)}
    assert set(totals) == {"baseline", "revenue_decline", "rate_increase", "combined"}
    assert totals["baseline"]["profit_delta_sgd"] == "0.00"
    assert totals["combined"]["company_months"] == "36"

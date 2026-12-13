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
    animation = workbook.find("./style/style-rule[@element='animation']/format[@attr='animation-on']")
    assert animation is not None and animation.get("value") == "true"
    currency_fields = [column for column in workbook.findall(".//column") if column.get("name", "").endswith("_sgd]")]
    assert currency_fields
    assert {column.get("default-format") for column in currency_fields} == {'c"S$"#,##0.00;-"S$"#,##0.00'}
    views = workbook.findall("./worksheets/worksheet/table/view")
    assert len(views) == 3
    cards = workbook.findall(".//zone[@type-v2='filter']")
    assert len(cards) == 3
    shared_filters = workbook.findall("./shared-views/shared-view/filter")
    assert {item.attrib["column"] for item in shared_filters} == {card.attrib["param"] for card in cards}
    for view in views:
        assert view.find("filter") is None
        assert {item.text for item in view.findall("slices/column")} == {card.attrib["param"] for card in cards}
    assert workbook.find(".//zone[@type-v2='color']") is not None
    layout = workbook.find("./dashboards/dashboard/zones/zone")
    assert layout is not None
    assert [child.tag for child in layout] == ["zone"] * 9 + ["zone-style"]
    identifiers = workbook.findall("./worksheets/worksheet/simple-id") + workbook.findall("./dashboards/dashboard/simple-id")
    assert len({item.attrib["uuid"] for item in identifiers}) == 4
    manifest = workbook.find("./document-format-change-manifest")
    assert manifest is not None
    assert manifest.find("./SheetIdentifierTracking") is not None
    assert manifest.find("./_.fcp.ExplainData_AuthorControls.true...ExplainData_AuthorControls") is not None
    assert workbook.find("./_.fcp.ExplainData_AuthorControls.true...explain-data/explanation-types") is not None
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
        "actionButton", "barChart", "lineChart", "slicer", "slicer", "slicer", "tableEx", "textbox",
    ]
    reset = next(item for item in visuals if item["visual"]["visualType"] == "actionButton")
    action = reset["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]
    assert action["type"]["expr"]["Literal"]["Value"] == "'ClearAllSlicers'"
    assert {style["selector"]["id"] for style in reset["visual"]["objects"]["fill"] if "selector" in style} == {
        "default", "hover", "selected",
    }
    assert [item["visual"]["visualType"] for item in sorted(visuals, key=lambda item: item["position"]["tabOrder"])[:5]] == [
        "textbox", "slicer", "slicer", "slicer", "actionButton",
    ]
    assert "REMOVEFILTERS(Results[Scenario label], Results[Scenario order])" in table
    assert all(f"measure '{measure}'" in table for measure in ("Revenue effect (SGD)", "Interest effect (SGD)", "Loss periods"))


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
    snapshot = json.loads(data[1])
    assert len(snapshot["rows"]) == 144
    assert all(int(row[5]) == int(row[6]) + int(row[7]) for row in snapshot["rows"])
    stress = snapshot["stress"]
    observations = stress["observations"]
    assert len(observations) == 36
    assert all(len(row[3]) == 30 for row in observations)
    columns = len(stress["rates"])
    baseline_index = stress["revenue"].index("0") * columns + stress["rates"].index(0)
    combined_index = stress["revenue"].index("-10") * columns + stress["rates"].index(200)
    combined = {(row[0], row[1]): row[4] for row in snapshot["rows"] if row[2] == "combined"}
    for company, month, baseline, results in observations:
        assert results[baseline_index] == baseline
        assert results[combined_index] == combined[(company, month)]
    with (demo / "scenario_totals.csv").open(encoding="utf-8", newline="") as source:
        totals = {row["scenario_id"]: row for row in csv.DictReader(source)}
    assert set(totals) == {"baseline", "revenue_decline", "rate_increase", "combined"}
    assert totals["baseline"]["profit_delta_sgd"] == "0.00"
    assert totals["combined"]["company_months"] == "36"

"""Write a portable Power BI Project with PBIR visuals and a TMDL model."""

import csv
import hashlib
import io
import json
from pathlib import Path


SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
REPORT_SCHEMA = "item/report/definition/"
REPORT = "Risk.Report"
MODEL = "Risk.SemanticModel"
TABLE = "Results"
PAGE = "1ecb8895cae2461ba7f5"
COLUMNS = {
    "Company": ("company_id", "string", "STRING"),
    "Month": ("month", "string", "STRING"),
    "Scenario": ("scenario_id", "string", "STRING"),
    "BaselineProfit": ("baseline_pre_tax_profit_sgd", "decimal", "CURRENCY"),
    "ScenarioProfit": ("scenario_pre_tax_profit_sgd", "decimal", "CURRENCY"),
    "ProfitDelta": ("profit_delta_sgd", "decimal", "CURRENCY"),
}
MEASURES = {
    "Baseline profit (SGD)":
        "CALCULATE(SUM(Results[ScenarioProfit]), Results[Scenario] = \"baseline\")",
    "Scenario profit (SGD)":
        "IF(HASONEVALUE(Results[Scenario]), SUM(Results[ScenarioProfit]))",
    "Profit change (SGD)":
        "IF(HASONEVALUE(Results[Scenario]), SUM(Results[ProfitDelta]))",
}


def _json(path: Path, schema: str, **content: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"$schema": SCHEMA + schema + "/schema.json", **content}, indent=2) + "\n", encoding="utf-8")


def _model(path: Path, data: bytes) -> None:
    model = path / MODEL
    definition = model / "definition"
    tables = definition / "tables"
    tables.mkdir(parents=True)
    _json(model / "definition.pbism", "item/semanticModel/definitionProperties/1.0.0", version="4.2")
    (definition / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n", encoding="utf-8")
    (definition / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-US\n\nref table Results\n", encoding="utf-8",
    )

    types = ", ".join(f'"{name}", {dax_type}' for name, (_, _, dax_type) in COLUMNS.items())
    rows = []
    for csv_row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")):
        values = []
        for source, _, dax_type in COLUMNS.values():
            value = csv_row[source]
            values.append('"' + value.replace('"', '""') + '"' if dax_type == "STRING" else value)
        rows.append("\t\t\t\t\t{ " + ", ".join(values) + " }")
    lines = ["table Results"]
    for name, (_, dtype, _) in COLUMNS.items():
        lines += ["", f"\tcolumn {name}", f"\t\tdataType: {dtype}", "\t\tsummarizeBy: none",
                  "\t\tisNameInferred", f"\t\tsourceColumn: [{name}]"]
    for name, expression in MEASURES.items():
        lines += ["", f"\tmeasure '{name}' = {expression}", "\t\tformatString: #,##0.00;(#,##0.00);0.00"]
    lines += [
        "", "\tpartition Results = calculated", "\t\tmode: import", "\t\tsource =",
        f"\t\t\tDATATABLE({types},",
        "\t\t\t\t{",
        ",\n".join(rows),
        "\t\t\t\t}",
        "\t\t\t)",
        "",
        f"\tannotation SnapshotSHA256 = {hashlib.sha256(data).hexdigest()}",
    ]
    (tables / "Results.tmdl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _binding(name: str) -> dict:
    return {
        "field": {"Measure" if name in MEASURES else "Column": {
            "Expression": {"SourceRef": {"Entity": TABLE}}, "Property": name,
        }},
        "queryRef": f"{TABLE}.{name}",
        "nativeQueryRef": name,
    }


def _literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def _visual(
    page: Path, index: int, kind: str, title: str, geometry: tuple[int, int, int, int],
    roles: dict[str, tuple[str, ...]],
) -> None:
    name = f"{index:020x}"
    x, y, width, height = geometry
    visual = {
        "visualType": kind,
        "query": {"queryState": {
            role: {"projections": [_binding(field) for field in fields]}
            for role, fields in roles.items()
        }},
        "visualContainerObjects": {
            "title": [{"properties": {"show": _literal("true"), "text": _literal(f"'{title}'")}}],
        },
        "drillFilterOtherVisuals": True,
    }
    if kind == "slicer":
        visual["objects"] = {"data": [{"properties": {"mode": _literal("'Dropdown'")}}]}
    _json(
        page / "visuals" / name / "visual.json", REPORT_SCHEMA + "visualContainer/2.7.0",
        name=name, position={"x": x, "y": y, "z": index * 1000, "width": width, "height": height,
                             "tabOrder": index * 1000}, visual=visual,
    )


def write_project(path: Path, data: bytes) -> None:
    _model(path, data)
    _json(path / "Risk.pbip", "pbip/pbipProperties/1.0.0", version="1.0", artifacts=[{"report": {"path": REPORT}}],
          settings={"enableAutoRecovery": True})
    base = path / REPORT
    _json(base / "definition.pbir", "item/report/definitionProperties/2.0.0", version="4.0",
          datasetReference={"byPath": {"path": f"../{MODEL}"}})
    definition = base / "definition"
    _json(definition / "version.json", REPORT_SCHEMA + "versionMetadata/1.0.0", version="2.0.0")
    _json(definition / "report.json", REPORT_SCHEMA + "report/3.0.0", themeCollection={})
    _json(definition / "pages" / "pages.json", REPORT_SCHEMA + "pagesMetadata/1.0.0",
          pageOrder=[PAGE], activePageName=PAGE)
    page = definition / "pages" / PAGE
    _json(page / "page.json", REPORT_SCHEMA + "page/2.0.0", name=PAGE,
          displayName="Financial scenarios | Synthetic data", displayOption="FitToPage", width=1200, height=735)
    _visual(page, 1, "slicer", "Company", (32, 20, 345, 102), {"Values": ("Company",)})
    _visual(page, 2, "slicer", "Month", (420, 20, 345, 102), {"Values": ("Month",)})
    _visual(page, 3, "slicer", "Scenario", (807, 20, 345, 102), {"Values": ("Scenario",)})
    _visual(page, 4, "lineChart", "Monthly pre-tax profit (SGD)", (32, 145, 1120, 320),
            {"Category": ("Month",), "Y": ("Scenario profit (SGD)",), "Series": ("Scenario",)})
    _visual(page, 5, "clusteredBarChart", "Profit change against baseline (SGD)", (32, 485, 610, 225),
            {"Category": ("Scenario",), "Y": ("Profit change (SGD)",)})
    _visual(page, 6, "tableEx", "Scenario totals (SGD)", (665, 485, 487, 225),
            {"Values": ("Scenario", "Baseline profit (SGD)", "Scenario profit (SGD)", "Profit change (SGD)")})

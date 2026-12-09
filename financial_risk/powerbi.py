"""Write a portable Power BI Project with PBIR visuals and a TMDL model."""

import csv
import hashlib
import io
import json
from pathlib import Path

from .presentation import BORDER, CANVAS, DATA_NOTE, HEADER, INK, SCENARIO_STYLE, SUBTITLE, TEAL, TITLE


SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
REPORT_SCHEMA = "item/report/definition/"
REPORT = "Risk.Report"
MODEL = "Risk.SemanticModel"
TABLE = "Results"
PAGE = "1ecb8895cae2461ba7f5"
SCENARIO_LABEL = "Scenario label"
SCENARIO_ORDER = "Scenario order"
MONTH_LABEL = "Month label"
COMPANY_LABEL = "Company label"
COLUMNS = {
    "Company": ("company_id", "string", "STRING"),
    "Month": ("month", "string", "STRING"),
    "Scenario": ("scenario_id", "string", "STRING"),
    "BaselineProfit": ("baseline_pre_tax_profit_sgd", "decimal", "CURRENCY"),
    "ScenarioProfit": ("scenario_pre_tax_profit_sgd", "decimal", "CURRENCY"),
    "ProfitDelta": ("profit_delta_sgd", "decimal", "CURRENCY"),
    "BaselineRevenue": ("revenue_sgd", "decimal", "CURRENCY"),
    "ScenarioRevenue": ("scenario_revenue_sgd", "decimal", "CURRENCY"),
    "BaselineInterest": ("baseline_interest_expense_sgd", "decimal", "CURRENCY"),
    "ScenarioInterest": ("scenario_interest_expense_sgd", "decimal", "CURRENCY"),
}
MEASURES = {
    "Baseline profit (SGD)":
        f'CALCULATE(SUM(Results[ScenarioProfit]), REMOVEFILTERS(Results[{SCENARIO_LABEL}], '
        f'Results[{SCENARIO_ORDER}]), Results[Scenario] = "baseline")',
    "Scenario profit (SGD)":
        "IF(HASONEVALUE(Results[Scenario]), SUM(Results[ScenarioProfit]))",
    "Profit change (SGD)":
        "IF(HASONEVALUE(Results[Scenario]), SUM(Results[ProfitDelta]))",
    "Revenue effect (SGD)":
        "IF(HASONEVALUE(Results[Scenario]), SUM(Results[ScenarioRevenue]) - SUM(Results[BaselineRevenue]))",
    "Interest effect (SGD)":
        "IF(HASONEVALUE(Results[Scenario]), SUM(Results[BaselineInterest]) - SUM(Results[ScenarioInterest]))",
    "Loss periods":
        "IF(HASONEVALUE(Results[Scenario]), COALESCE(CALCULATE(COUNTROWS(Results), Results[ScenarioProfit] < 0), 0))",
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
    labels = ", ".join(f'"{scenario}", "{label}"' for scenario, (label, _) in SCENARIO_STYLE.items())
    order = ", ".join(f'"{scenario}", {index}' for index, scenario in enumerate(SCENARIO_STYLE))
    lines += [
        "", f"\tcolumn '{SCENARIO_ORDER}' = SWITCH(Results[Scenario], {order}, 99)",
        "\t\tdataType: int64", "\t\tisHidden", "\t\tsummarizeBy: none",
        "", f"\tcolumn '{SCENARIO_LABEL}' = SWITCH(Results[Scenario], {labels}, Results[Scenario])",
        "\t\tdataType: string", f"\t\tsortByColumn: '{SCENARIO_ORDER}'", "\t\tsummarizeBy: none",
        "", f"\tcolumn '{MONTH_LABEL}' = LEFT(Results[Month], 7)",
        "\t\tdataType: string", "\t\tsummarizeBy: none",
        "", f"\tcolumn '{COMPANY_LABEL}' = SUBSTITUTE(Results[Company], \"FICTIONAL_\", \"Fictional \")",
        "\t\tdataType: string", "\t\tsummarizeBy: none",
    ]
    for name, expression in MEASURES.items():
        number_format = "#,##0" if name == "Loss periods" else "#,##0.00;-#,##0.00;0.00"
        lines += ["", f"\tmeasure '{name}' = {expression}", f"\t\tformatString: {number_format}"]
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
        "nativeQueryRef": name.removesuffix(" label"),
    }


def _literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def _fill(color: str) -> dict:
    return {"solid": {"color": _literal(f"'{color}'")}}


def _write_visual(page: Path, index: int, geometry: tuple[int, int, int, int], visual: dict) -> None:
    name = f"{index:020x}"
    x, y, width, height = geometry
    _json(
        page / "visuals" / name / "visual.json", REPORT_SCHEMA + "visualContainer/2.7.0",
        name=name, position={"x": x, "y": y, "z": index * 1000, "width": width, "height": height,
                             "tabOrder": index * 1000}, visual=visual,
    )


def _heading(page: Path) -> None:
    paragraphs = [
        {"textRuns": [{"value": value, "textStyle": {
            "fontFamily": "Segoe UI", "fontSize": size, "color": color, "fontWeight": weight,
        }}]}
        for value, size, color, weight in (
            (TITLE, "23pt", "#FFFFFF", "bold"),
            (SUBTITLE + "  ·  " + DATA_NOTE, "11pt", "#D6E9ED", "normal"),
        )
    ]
    _write_visual(page, 7, (0, 0, 1280, 94), {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
        "visualContainerObjects": {
            "background": [{"properties": {"show": _literal("true"), "color": _fill(HEADER),
                                           "transparency": _literal("0D")}}],
            "padding": [{"properties": {
                side: _literal("26D" if side in ("left", "right") else "10D")
                for side in ("top", "bottom", "left", "right")
            }}],
        },
    })


def _visual(
    page: Path, index: int, kind: str, title: str, geometry: tuple[int, int, int, int],
    roles: dict[str, tuple[str, ...]],
) -> None:
    title_properties = {"show": _literal("true"), "text": _literal(f"'{title}'"),
                        "fontColor": _fill(INK), "fontSize": _literal("13D"), "bold": _literal("true")}
    visual = {
        "visualType": kind,
        "query": {"queryState": {
            role: {"projections": [_binding(field) for field in fields]}
            for role, fields in roles.items()
        }},
        "visualContainerObjects": {
            "title": [{"properties": title_properties}],
            "background": [{"properties": {"show": _literal("true"), "color": _fill("#FFFFFF"),
                                           "transparency": _literal("0D")}}],
            "border": [{"properties": {"show": _literal("true"), "color": _fill(BORDER)}}],
            "padding": [{"properties": {side: _literal("9D") for side in ("top", "bottom", "left", "right")}}],
        },
        "drillFilterOtherVisuals": True,
    }
    if kind == "slicer":
        visual["objects"] = {
            "data": [{"properties": {"mode": _literal("'Dropdown'")}}],
            "header": [{"properties": {"show": _literal("false")}}],
        }
    elif kind == "barChart":
        visual["objects"] = {
            "legend": [{"properties": {"show": _literal("true")}}],
            "dataPoint": [
                {"selector": {"metadata": f"{TABLE}.{measure}"}, "properties": {"fill": _fill(color)}}
                for measure, color in (("Revenue effect (SGD)", TEAL), ("Interest effect (SGD)", "#A85C10"))
            ],
        }
    _write_visual(page, index, geometry, visual)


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
          displayName="Scenario analysis", displayOption="FitToPage", width=1280, height=805,
          objects={"background": [{"properties": {"color": _fill(CANVAS), "transparency": _literal("0D")}}]})
    _heading(page)
    _visual(page, 1, "slicer", "Company", (24, 110, 400, 95), {"Values": (COMPANY_LABEL,)})
    _visual(page, 2, "slicer", "Month", (440, 110, 400, 95), {"Values": (MONTH_LABEL,)})
    _visual(page, 3, "slicer", "Scenario", (856, 110, 400, 95), {"Values": (SCENARIO_LABEL,)})
    _visual(page, 4, "lineChart", "Monthly pre-tax profit (SGD)", (24, 220, 1232, 306),
            {"Category": (MONTH_LABEL,), "Y": ("Scenario profit (SGD)",), "Series": (SCENARIO_LABEL,),
             "Tooltips": ("Profit change (SGD)", "Loss periods")})
    _visual(page, 5, "barChart", "What drives the profit change (SGD)", (24, 541, 505, 243),
            {"Category": (SCENARIO_LABEL,), "Y": ("Revenue effect (SGD)", "Interest effect (SGD)")})
    _visual(page, 6, "tableEx", "Profit and loss-making company-months", (545, 541, 711, 243),
            {"Values": (SCENARIO_LABEL, "Baseline profit (SGD)", "Scenario profit (SGD)",
                        "Profit change (SGD)", "Loss periods")})

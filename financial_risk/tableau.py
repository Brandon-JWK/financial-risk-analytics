"""Create the packaged Tableau scenario dashboard from a verified CSV."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .csv_io import RESULT_COLUMNS
from .presentation import BORDER, CANVAS, DATA_NOTE, HEADER, INK, MUTED, SCENARIO_STYLE, SUBTITLE, TITLE


SOURCE = "textscan.finrisk"
CAPTION = "Synthetic scenario results"
FILENAME = "scenario_results.csv"
EXPLAIN_DATA_FEATURE = "_.fcp.ExplainData_AuthorControls.true..."
DIMENSIONS = {"company_id": "Company", "month": "Month", "scenario_id": "Scenario"}
LABELS = {
    "scenario_pre_tax_profit_sgd": "Pre-tax profit (SGD)",
    "baseline_pre_tax_profit_sgd": "Baseline profit (SGD)",
    "profit_delta_sgd": "Profit change (SGD)",
}
CHARTS = (
    ("Monthly pre-tax profit", "month", "scenario_pre_tax_profit_sgd", "Line"),
    ("Profit change by scenario", "scenario_id", "profit_delta_sgd", "Bar"),
    ("Profit change by company", "company_id", "profit_delta_sgd", "Bar"),
)


def _type(field: str) -> str:
    if field in DIMENSIONS:
        return "string"
    return "integer" if field.endswith("_bps") else "real"


def _field(field: str) -> str:
    if field in DIMENSIONS:
        return f"[none:{field}:nk]"
    return f"[sum:{field}:qk]"


def _ref(field: str) -> str:
    return f"[{SOURCE}].{_field(field)}"


def _column(field: str) -> dict[str, str]:
    measure = field not in DIMENSIONS
    attributes = {
        "name": f"[{field}]",
        "caption": DIMENSIONS.get(field, LABELS.get(field, field)),
        "datatype": _type(field),
        "role": "measure" if measure else "dimension",
        "type": "quantitative" if measure else "nominal",
    }
    if field.endswith("_sgd"):
        attributes["default-format"] = 'c"S$"#,##0.00;-"S$"#,##0.00'
    return attributes


def _field_definition(parent: ET.Element, field: str) -> ET.Element:
    column = ET.SubElement(parent, "column", _column(field))
    if field == "scenario_id":
        aliases = ET.SubElement(column, "aliases")
        for scenario, (label, _) in SCENARIO_STYLE.items():
            ET.SubElement(aliases, "alias", {"key": f'"{scenario}"', "value": label})
    return column


def _source(root: ET.Element) -> None:
    datasources = ET.SubElement(root, "datasources")
    datasource = ET.SubElement(datasources, "datasource", {
        "name": SOURCE, "caption": CAPTION, "inline": "true", "version": "18.1",
    })
    connection = ET.SubElement(datasource, "connection", {
        "class": "textscan", "directory": "Data", "filename": FILENAME,
    })
    csv_table = FILENAME.replace(".", "#")
    relation = ET.SubElement(connection, "relation", {
        "name": csv_table, "table": f"[{csv_table}]", "type": "table",
    })
    columns = ET.SubElement(relation, "columns", {
        "character-set": "UTF-8", "header": "yes", "locale": "en_US", "separator": ",",
    })
    for index, field in enumerate(RESULT_COLUMNS):
        ET.SubElement(columns, "column", {"datatype": _type(field), "name": field, "ordinal": str(index)})
        _field_definition(datasource, field)


def _title(node: ET.Element, title: str) -> None:
    layout = ET.SubElement(node, "layout-options")
    header = ET.SubElement(layout, "title")
    text = ET.SubElement(header, "formatted-text")
    ET.SubElement(text, "run", {"bold": "true", "fontsize": "15", "fontcolor": INK}).text = title


def _document_id(node: ET.Element, name: str) -> None:
    identifier = uuid5(NAMESPACE_URL, f"urn:finrisk:tableau:{node.tag}:{name}")
    ET.SubElement(node, "simple-id", {"uuid": "{" + str(identifier).upper() + "}"})


def _view_dependencies(view: ET.Element, fields: tuple[str, ...]) -> None:
    sources = ET.SubElement(view, "datasources")
    ET.SubElement(sources, "datasource", {"caption": CAPTION, "name": SOURCE})
    dependencies = ET.SubElement(view, "datasource-dependencies", {"datasource": SOURCE})
    for field in fields:
        column = _field_definition(dependencies, field)
        ET.SubElement(dependencies, "column-instance", {
            "column": f"[{field}]", "derivation": "None" if field in DIMENSIONS else "Sum",
            "name": _field(field), "pivot": "key", "type": column.attrib["type"],
        })


def _shared_filters(workbook: ET.Element) -> None:
    # A shared view applies each dashboard filter to every sheet using the source.
    view = ET.SubElement(ET.SubElement(workbook, "shared-views"), "shared-view", {"name": SOURCE})
    _view_dependencies(view, tuple(DIMENSIONS))
    for field in DIMENSIONS:
        filter_node = ET.SubElement(view, "filter", {"class": "categorical", "column": _ref(field)})
        ET.SubElement(filter_node, "groupfilter", {"function": "level-members", "level": _field(field)})


def _worksheet(
    worksheets: ET.Element, name: str, axis: str, measure: str, mark: str,
) -> None:
    worksheet = ET.SubElement(worksheets, "worksheet", {"name": name})
    _title(worksheet, name)
    table = ET.SubElement(worksheet, "table")
    view = ET.SubElement(table, "view")
    _view_dependencies(view, (*DIMENSIONS, measure))
    slice_node = ET.SubElement(view, "slices")
    for field in DIMENSIONS:
        ET.SubElement(slice_node, "column").text = _ref(field)
    ET.SubElement(view, "aggregation", {"value": "true"})
    style = ET.SubElement(table, "style")
    palette = ET.SubElement(ET.SubElement(style, "style-rule", {"element": "mark"}), "encoding", {
        "attr": "color", "field": _field("scenario_id"), "type": "palette",
    })
    for scenario, (_, color) in SCENARIO_STYLE.items():
        ET.SubElement(ET.SubElement(palette, "map", {"to": color}), "bucket").text = f'"{scenario}"'
    pane = ET.SubElement(ET.SubElement(table, "panes"), "pane")
    ET.SubElement(ET.SubElement(pane, "view"), "breakdown", {"value": "auto"})
    ET.SubElement(pane, "mark", {"class": mark})
    ET.SubElement(ET.SubElement(pane, "encodings"), "color", {"column": _ref("scenario_id")})
    rows, columns = (_ref(measure), _ref(axis)) if mark == "Line" else (_ref(axis), _ref(measure))
    if axis == "company_id":
        rows = f"({rows} / {_ref('scenario_id')})"
    ET.SubElement(table, "rows").text = rows
    ET.SubElement(table, "cols").text = columns
    _document_id(worksheet, name)


def _zone(parent: ET.Element, zone_id: int, x: int, y: int, w: int, h: int, **options: str) -> ET.Element:
    attrs = {key: str(value) for key, value in {"id": zone_id, "x": x, "y": y, "w": w, "h": h}.items()}
    return ET.SubElement(parent, "zone", {**attrs, **options})


def _zone_style(zone: ET.Element, background: str, margin: int = 0, border: str | None = None) -> None:
    style = ET.SubElement(zone, "zone-style")
    attributes = {"background-color": background, "margin": str(margin)}
    if border:
        attributes.update({"border-color": border, "border-style": "solid", "border-width": "1"})
    for name, value in attributes.items():
        ET.SubElement(style, "format", {"attr": name, "value": value})


def _text_zone(zone: ET.Element, lines: tuple[tuple[str, str, str, bool], ...]) -> None:
    text = ET.SubElement(zone, "formatted-text")
    for label, size, color, bold in lines:
        ET.SubElement(text, "run", {"fontsize": size, "fontcolor": color, "bold": str(bold).lower()}).text = label


def _dashboard(root: ET.Element) -> None:
    dashboard = ET.SubElement(ET.SubElement(root, "dashboards"), "dashboard", {"name": TITLE})
    ET.SubElement(dashboard, "size", {
        "maxwidth": "1280", "minwidth": "1280", "maxheight": "850", "minheight": "850",
        "sizing-mode": "fixed",
    })
    top = _zone(ET.SubElement(dashboard, "zones"), 1, 0, 0, 100000, 100000, **{"type-v2": "layout-basic"})
    header = _zone(top, 2, 0, 0, 100000, 12400, **{"type-v2": "text", "is-floating": "true"})
    _text_zone(header, ((TITLE + "\n", "23", "#FFFFFF", True), (SUBTITLE, "11", "#C9E0E5", False)))
    _zone_style(header, HEADER, margin=17)
    note = _zone(top, 3, 2200, 13000, 95500, 3500, **{"type-v2": "text", "is-floating": "true"})
    _text_zone(note, (
        (DATA_NOTE, "11", INK, True),
        ("   ·   Filters apply to all charts. Hover over a mark for its exact value.", "11", MUTED, False),
    ))
    for position, field in enumerate(DIMENSIONS):
        card = _zone(top, 4 + position, 2200 + 32200 * position, 16900, 31100, 6900, **{
            "type-v2": "filter", "name": CHARTS[0][0], "param": _ref(field), "mode": "dropdown",
            "is-floating": "true",
        })
        _zone_style(card, "#FFFFFF", margin=5, border=BORDER)
    layouts = ((2200, 29200, 95500, 32300), (2200, 62900, 46200, 34500), (49700, 62900, 48000, 34500))
    for zone_id, ((name, *_), location) in enumerate(zip(CHARTS, layouts), start=7):
        chart = _zone(top, zone_id, *location, name=name, **{"is-floating": "true"})
        _zone_style(chart, "#FFFFFF", margin=7, border=BORDER)
    legend = _zone(top, 10, 2200, 24400, 95500, 4100, **{
        "type-v2": "color", "name": CHARTS[0][0], "param": _ref("scenario_id"),
        "pane-specification-id": "0", "legend-orientation": "horizontal", "show-title": "false",
        "is-floating": "true",
    })
    _zone_style(legend, "#FFFFFF", margin=4)
    # Tableau requires child zones before the container's zone-style element.
    _zone_style(top, CANVAS)
    _document_id(dashboard, TITLE)
    windows = ET.SubElement(root, "windows", {"source-height": "72"})
    window = ET.SubElement(windows, "window", {"class": "dashboard", "name": TITLE, "maximized": "true"})
    viewpoints = ET.SubElement(window, "viewpoints")
    for name, *_ in CHARTS:
        ET.SubElement(ET.SubElement(viewpoints, "viewpoint", {"name": name}), "zoom", {"type": "entire-view"})
    ET.SubElement(window, "active", {"id": "-1"})


def write_workbook(path: Path, data: bytes) -> None:
    workbook = ET.Element("workbook", {
        "source-platform": "win", "version": "18.1", "source-build": "2026.2.0 (20262.26.0708.1337)",
    })
    manifest = ET.SubElement(workbook, "document-format-change-manifest")
    ET.SubElement(manifest, EXPLAIN_DATA_FEATURE + "ExplainData_AuthorControls")
    ET.SubElement(manifest, "SheetIdentifierTracking")
    animation = ET.SubElement(ET.SubElement(workbook, "style"), "style-rule", {"element": "animation"})
    ET.SubElement(animation, "format", {"attr": "animation-on", "value": "true"})
    _source(workbook)
    _shared_filters(workbook)
    worksheets = ET.SubElement(workbook, "worksheets")
    for chart in CHARTS:
        _worksheet(worksheets, *chart)
    _dashboard(workbook)
    explain_data = ET.SubElement(workbook, EXPLAIN_DATA_FEATURE + "explain-data", {
        "enabled-for-viewer": "false", "extreme-values-enabled-for-all": "false",
    })
    ET.SubElement(explain_data, "explanation-types")
    ET.indent(workbook)
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as package:
        package.writestr("Financial Risk.twb", ET.tostring(workbook, encoding="utf-8", xml_declaration=True))
        package.writestr(f"Data/{FILENAME}", data)

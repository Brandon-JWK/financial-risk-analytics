"""Create the packaged Tableau scenario dashboard from a verified CSV."""

from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .csv_io import RESULT_COLUMNS


SOURCE = "textscan.finrisk"
CAPTION = "Synthetic scenario results"
FILENAME = "scenario_results.csv"
TITLE = "Financial Risk | Scenario overview"
DIMENSIONS = {"company_id": "Company", "month": "Month", "scenario_id": "Scenario"}
LABELS = {
    "scenario_pre_tax_profit_sgd": "Pre-tax profit (SGD)",
    "baseline_pre_tax_profit_sgd": "Baseline profit (SGD)",
    "profit_delta_sgd": "Profit change (SGD)",
}
CHARTS = (
    ("Monthly pre-tax profit", "month", "scenario_pre_tax_profit_sgd", "Line"),
    ("Impact by scenario", "scenario_id", "profit_delta_sgd", "Bar"),
    ("Impact by company and scenario", "company_id", "profit_delta_sgd", "Bar"),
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
        attributes["default-format"] = 'c"S$"#,##0.00;("S$"#,##0.00)'
    return attributes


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
        ET.SubElement(datasource, "column", _column(field))


def _title(node: ET.Element, title: str, size: str = "15") -> None:
    layout = ET.SubElement(node, "layout-options")
    header = ET.SubElement(layout, "title")
    text = ET.SubElement(header, "formatted-text")
    ET.SubElement(text, "run", {"bold": "true", "fontsize": size, "fontcolor": "#13253b"}).text = title


def _worksheet(
    worksheets: ET.Element, name: str, axis: str, measure: str, mark: str,
) -> None:
    worksheet = ET.SubElement(worksheets, "worksheet", {"name": name})
    _title(worksheet, name)
    table = ET.SubElement(worksheet, "table")
    view = ET.SubElement(table, "view")
    sources = ET.SubElement(view, "datasources")
    ET.SubElement(sources, "datasource", {"caption": CAPTION, "name": SOURCE})
    dependencies = ET.SubElement(view, "datasource-dependencies", {"datasource": SOURCE})
    for field in (*DIMENSIONS, measure):
        ET.SubElement(dependencies, "column", _column(field))
        ET.SubElement(dependencies, "column-instance", {
            "column": f"[{field}]", "derivation": "None" if field in DIMENSIONS else "Sum",
            "name": _field(field), "pivot": "key", "type": _column(field)["type"],
        })
    slices = []
    for position, field in enumerate(DIMENSIONS, start=1):
        filter_node = ET.SubElement(view, "filter", {
            "class": "categorical", "column": _ref(field), "filter-group": str(position),
        })
        ET.SubElement(filter_node, "groupfilter", {"function": "level-members", "level": _field(field)})
        slices.append(_ref(field))
    slice_node = ET.SubElement(view, "slices")
    for field in slices:
        ET.SubElement(slice_node, "column").text = field
    ET.SubElement(view, "aggregation", {"value": "true"})
    ET.SubElement(table, "style")
    pane = ET.SubElement(ET.SubElement(table, "panes"), "pane")
    ET.SubElement(ET.SubElement(pane, "view"), "breakdown", {"value": "auto"})
    ET.SubElement(pane, "mark", {"class": mark})
    ET.SubElement(ET.SubElement(pane, "encodings"), "color", {"column": _ref("scenario_id")})
    rows, columns = (_ref(measure), _ref(axis)) if mark == "Line" else (_ref(axis), _ref(measure))
    if axis == "company_id":
        rows = f"({rows} / {_ref('scenario_id')})"
    ET.SubElement(table, "rows").text = rows
    ET.SubElement(table, "cols").text = columns


def _zone(parent: ET.Element, zone_id: int, x: int, y: int, w: int, h: int, **options: str) -> ET.Element:
    attrs = {key: str(value) for key, value in {"id": zone_id, "x": x, "y": y, "w": w, "h": h}.items()}
    return ET.SubElement(parent, "zone", {**attrs, **options})


def _dashboard(root: ET.Element) -> None:
    dashboard = ET.SubElement(ET.SubElement(root, "dashboards"), "dashboard", {"name": TITLE})
    _title(dashboard, TITLE, "22")
    ET.SubElement(dashboard, "size", {
        "maxwidth": "1240", "minwidth": "1240", "maxheight": "790", "minheight": "790",
        "sizing-mode": "fixed",
    })
    top = _zone(ET.SubElement(dashboard, "zones"), 1, 0, 0, 100000, 100000, **{"type-v2": "layout-basic"})
    _zone(top, 2, 2300, 1600, 94000, 5500, **{"type-v2": "title", "is-floating": "true"})
    note = _zone(top, 3, 2300, 7300, 94000, 4500, **{"type-v2": "text", "is-floating": "true"})
    ET.SubElement(ET.SubElement(note, "formatted-text"), "run", {
        "fontsize": "12", "fontcolor": "#415770",
    }).text = "Fictional companies, SGD. Shocks hold operating costs and debt fixed. Use the filters to compare results."
    for position, field in enumerate(DIMENSIONS):
        _zone(top, 4 + position, 2300 + 30600 * position, 12500, 29100, 8200, **{
            "type-v2": "filter", "name": CHARTS[0][0], "param": _ref(field), "mode": "dropdown",
            "is-floating": "true",
        })
    layouts = ((2300, 22000, 95300, 37000), (2300, 60300, 45000, 36900), (48600, 60300, 49000, 36900))
    for zone_id, ((name, *_), location) in enumerate(zip(CHARTS, layouts), start=7):
        _zone(top, zone_id, *location, name=name, **{"is-floating": "true"})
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
    _source(workbook)
    worksheets = ET.SubElement(workbook, "worksheets")
    for chart in CHARTS:
        _worksheet(worksheets, *chart)
    _dashboard(workbook)
    ET.indent(workbook)
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as package:
        package.writestr("Financial Risk.twb", ET.tostring(workbook, encoding="utf-8", xml_declaration=True))
        package.writestr(f"Data/{FILENAME}", data)

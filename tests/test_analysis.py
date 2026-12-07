from datetime import date
from decimal import Decimal

import pytest

from financial_risk.macro import MONTH_LABELS, SOURCE, parse_year
from financial_risk.scenarios import FinancialRecord
from financial_risk.sensitivity import sensitivity_grid


def test_sensitivity_captures_combined_shock_and_zero_shock():
    record = FinancialRecord(
        "FICTIONAL_TEST", date(2025, 1, 1), Decimal("100000"), Decimal("80000"), Decimal("120000"), 600,
    )
    grid = sensitivity_grid([record], [Decimal("-10"), Decimal("0")], [0, 200])
    results = {(row[0], row[1]): row[3:] for row in grid}
    assert results[(-10, 200)] == ("19400.00", "9200.00", "-10200.00", 0)
    assert results[(0, 0)] == ("19400.00", "19400.00", "0.00", 0)
    assert sensitivity_grid([record], [Decimal("-25")], [200])[0][-1] == 1
    with pytest.raises(ValueError, match="FICTIONAL_TEST"):
        sensitivity_grid([record], [Decimal("0")], [-601])


def test_macro_extract_uses_only_all_items_and_reports_gaps():
    series = {"DataSeries": "All Items", **{f"2025{month}": "101.1" for month in MONTH_LABELS}}
    response = {"success": True, "result": {"records": [series, {"DataSeries": "Other"}]}}
    rows = parse_year(response, 2025)
    assert len(rows) == 12
    assert rows[0] == ("2025-01-01", Decimal("101.1"), SOURCE)
    assert rows[-1][0] == "2025-12-01"
    series["2025May"] = "na"
    with pytest.raises(ValueError, match="2025-05-01"):
        parse_year(response, 2025)

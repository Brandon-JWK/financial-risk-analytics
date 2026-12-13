"""Display labels and colours used by the native BI reports."""

TITLE = "Financial Risk & Scenario Analytics"
SUBTITLE = "Pre-tax profit under revenue and borrowing-rate shocks"
DATA_NOTE = "Synthetic company data · SGD"
CANVAS = "#F1F5F9"
HEADER = "#112740"
INK = "#14263D"
MUTED = "#445D73"
BORDER = "#D3E0E6"
TEAL = "#005D57"

SCENARIO_STYLE = {
    "baseline": ("Baseline", "#536C86"),
    "revenue_decline": ("Revenue decline", "#A85C10"),
    "rate_increase": ("Rate increase", "#275DAD"),
    "combined": ("Combined shock", TEAL),
}

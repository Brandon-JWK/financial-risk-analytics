"""Display labels and colours used by the native BI reports."""

TITLE = "Financial Scenario Analytics"
SUBTITLE = "Pre-tax profit under revenue and borrowing-rate shocks"
DATA_NOTE = "Synthetic company data · SGD"
CANVAS = "#EDF3F6"
HEADER = "#123040"
INK = "#172C3A"
MUTED = "#4B6070"
BORDER = "#D3E0E6"
TEAL = "#006A5E"

SCENARIO_STYLE = {
    "baseline": ("Baseline", "#536C86"),
    "revenue_decline": ("Revenue decline", "#A85C10"),
    "rate_increase": ("Rate increase", "#275DAD"),
    "combined": ("Combined shock", TEAL),
}

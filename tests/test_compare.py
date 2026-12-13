import pandas as pd

from filings_monitor.compare import quarter_changes


def frame(revenue, dates):
    return pd.DataFrame({"revenue": revenue, "net_income": [v * 0.2 for v in revenue], "assets": [1000.0] * len(revenue)}, index=dates)


DATES = ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31"]


def test_quarter_and_year_changes():
    rows = {r["metric"]: r for r in quarter_changes(frame([100.0, 110.0, 120.0, 130.0, 150.0], DATES))}
    revenue = rows["revenue"]
    assert revenue["prior"] == 130.0 and round(revenue["qoq"], 4) == round(150 / 130 - 1, 4)
    assert revenue["year_ago"] == 100.0 and round(revenue["yoy"], 2) == 0.50


def test_gap_leaves_prior_quarter_empty():
    rows = {r["metric"]: r for r in quarter_changes(frame([100.0, 110.0, 120.0], ["2025-03-31", "2025-09-30", "2026-03-31"]))}
    assert rows["revenue"]["prior"] is None and rows["revenue"]["qoq"] is None

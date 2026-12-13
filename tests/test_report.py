from datetime import date

import pandas as pd

from filings_monitor.pipeline import run_pipeline
from filings_monitor.report import change, changes_html, export_frame, money, percent, review_html, sparkline, watchlist_html
from tests.helpers import FakeClient, make_facts


def test_money_formats():
    assert money(94_900_000_000) == "$94.9B"
    assert money(2_500_000) == "$2.5M"
    assert money(-1_200_000_000) == "-$1.2B"


def test_change_handles_short_series():
    assert change(pd.Series([5.0])) is None
    assert round(change(pd.Series([100.0, 110.0])), 2) == 0.10


def test_sparkline_needs_two_points():
    assert sparkline(pd.Series([1.0])) == ""
    assert "<svg" in sparkline(pd.Series([1.0, 2.0, 3.0]))


def test_html_includes_notes_and_flags():
    client = FakeClient({"SPIKE": make_facts([100, 102, 104, 106, 200])})
    results = run_pipeline(["SPIKE", "MISSING"], client, today=date(2024, 5, 1))
    table = watchlist_html(results)
    assert "Large change" in table and "Ticker not found" in table
    assert "Large change" in review_html(results)


def test_percent_formats():
    assert percent(0.123) == "+12.3%" and percent(None) == "n/a"


def test_changes_table_includes_ai_review():
    results = run_pipeline(["SPIKE"], FakeClient({"SPIKE": make_facts([100, 102, 104, 106, 200])}), today=date(2024, 5, 1))
    html = changes_html(results, {"SPIKE": "Revenue nearly doubled."})
    assert "Prior quarter" in html and "Revenue nearly doubled." in html and "AI review" in html


def test_export_is_tidy():
    results = run_pipeline(["SPIKE"], FakeClient({"SPIKE": make_facts([100, 102, 104, 106, 200])}), today=date(2024, 5, 1))
    table = export_frame(results)
    assert list(table.columns) == ["ticker", "quarter_end", "revenue", "net_income", "assets"]
    assert table["revenue"].iloc[-1] == 200 and str(table["revenue"].dtype) == "Int64"
    assert export_frame([]) is None

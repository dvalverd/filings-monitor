from datetime import date

from filings_monitor.parsing import apply_window, extract_quarterly
from tests.helpers import make_facts, make_long_facts


def test_quarterly_values_extracted():
    frame = extract_quarterly(make_facts([100, 102, 104, 106, 108]))
    assert len(frame) == 5
    assert frame["revenue"].iloc[-1] == 108


def test_annual_values_ignored():
    facts = make_facts([100, 102, 104, 106, 108])
    facts["facts"]["us-gaap"]["Revenues"]["units"]["USD"].append(
        {"start": "2023-01-01", "end": "2023-12-31", "val": 999, "form": "10-K"})
    assert len(extract_quarterly(facts)["revenue"].dropna()) == 5


def test_falls_back_to_next_tag():
    facts = make_facts([100, 102, 104, 106, 108])
    gaap = facts["facts"]["us-gaap"]
    gaap["SalesRevenueNet"] = gaap.pop("Revenues")
    assert extract_quarterly(facts)["revenue"].notna().all()


def test_tag_change_over_time_is_combined():
    facts = make_facts([100, 102, 104, 106, 108])
    gaap = facts["facts"]["us-gaap"]
    rows = gaap["Revenues"]["units"]["USD"]
    gaap["SalesRevenueNet"] = {"units": {"USD": rows[:2]}}
    gaap["Revenues"] = {"units": {"USD": rows[2:]}}
    frame = extract_quarterly(facts)
    assert frame["revenue"].notna().sum() == 5
    assert frame["revenue"].iloc[0] == 100 and frame["revenue"].iloc[-1] == 108


def test_most_recent_tag_wins_over_a_stale_tag():
    facts = make_facts([100, 102, 104, 106, 108])
    gaap = facts["facts"]["us-gaap"]
    rows = gaap["Revenues"]["units"]["USD"]
    gaap["RevenueFromContractWithCustomerExcludingAssessedTax"] = {"units": {"USD": [dict(r, val=1.0) for r in rows[:2]]}}
    frame = extract_quarterly(facts)
    assert frame["revenue"].iloc[-1] == 108 and frame["revenue"].iloc[0] == 100


def test_fourth_quarter_is_derived_from_the_annual_figure():
    def row(start, end, val, form="10-Q"):
        return {"start": start, "end": end, "val": val, "form": form}

    rows = [row("2023-01-01", "2023-03-31", 100), row("2023-04-01", "2023-06-30", 200), row("2023-07-01", "2023-09-30", 300),
            row("2023-01-01", "2023-12-31", 1000, "10-K")]
    facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": rows}}}}}
    frame = extract_quarterly(facts)
    assert frame["revenue"]["2023-12-31"] == 400


def test_no_derived_quarter_when_a_quarter_is_missing():
    def row(start, end, val, form="10-Q"):
        return {"start": start, "end": end, "val": val, "form": form}

    rows = [row("2023-01-01", "2023-03-31", 100), row("2023-07-01", "2023-09-30", 300), row("2023-01-01", "2023-12-31", 1000, "10-K")]
    frame = extract_quarterly({"facts": {"us-gaap": {"Revenues": {"units": {"USD": rows}}}}})
    assert "2023-12-31" not in frame["revenue"].dropna().index


def test_window_keeps_current_and_previous_year_only():
    frame = extract_quarterly(make_long_facts([100 + i for i in range(14)]))
    windowed = apply_window(frame, date(2023, 6, 1))
    assert windowed.index.min() >= "2022-01-01"
    assert windowed.index.max() > "2023-01-01"

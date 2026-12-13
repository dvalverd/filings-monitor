from datetime import date

from filings_monitor.parsing import extract_quarterly
from filings_monitor.validation import ERROR, validate
from tests.helpers import make_facts

TODAY = date(2024, 5, 1)


def run(revenue, income=None, count=5, today=TODAY):
    return validate(extract_quarterly(make_facts(revenue, income, count)), today=today)


def test_clean_data_has_no_findings():
    assert run([100, 102, 104, 106, 108]) == []


def test_revenue_jump_flagged():
    assert any(f.rule == "large_change" and f.metric == "revenue" for f in run([100, 102, 104, 106, 200]))


def test_income_above_revenue_flagged():
    findings = run([100, 102, 104, 106, 108], income=[20, 20, 20, 20, 500])
    assert any(f.rule == "income_above_revenue" for f in findings)


def test_thin_data_is_an_error():
    findings = run([100, 102, 104, 106, 108], count=2)
    assert any(f.severity == ERROR for f in findings)


def test_stale_data_flagged():
    findings = run([100, 102, 104, 106, 108], today=date(2025, 6, 1))
    assert any(f.rule == "stale_data" for f in findings)


def test_missing_quarter_is_not_a_large_change():
    facts = make_facts([100, 102, 104, 106, 160])
    rows = facts["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    del rows[3]
    frame = extract_quarterly(facts)
    assert not any(f.rule == "large_change" and f.metric == "revenue" for f in validate(frame, today=TODAY))


def test_thin_assets_is_ignored():
    facts = make_facts([100, 102, 104, 106, 108])
    facts["facts"]["us-gaap"]["Assets"]["units"]["USD"] = facts["facts"]["us-gaap"]["Assets"]["units"]["USD"][:2]
    assert validate(extract_quarterly(facts), today=TODAY) == []

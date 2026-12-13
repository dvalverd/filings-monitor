from datetime import date

from filings_monitor.pipeline import State, run_pipeline
from tests.helpers import FakeClient, make_facts

TODAY = date(2024, 5, 1)


def test_each_outcome_is_recorded():
    client = FakeClient({
        "GOOD": make_facts([100, 102, 104, 106, 108]),
        "SPIKE": make_facts([100, 102, 104, 106, 200]),
        "THIN": make_facts([100, 102, 104, 106, 108], count=2),
    })
    results = {r.ticker: r for r in run_pipeline(["GOOD", "SPIKE", "THIN", "MISSING"], client, today=TODAY)}
    assert results["GOOD"].state == State.VALIDATED and results["GOOD"].findings == []
    assert results["SPIKE"].state == State.VALIDATED and results["SPIKE"].findings
    assert results["THIN"].state == State.FAILED and "quarters" in results["THIN"].note
    assert results["MISSING"].state == State.FAILED


def test_failed_ticker_has_no_data():
    result = run_pipeline(["MISSING"], FakeClient({}), today=TODAY)[0]
    assert result.frame is None

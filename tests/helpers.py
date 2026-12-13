QUARTERS = [("2023-01-01", "2023-03-31"), ("2023-04-01", "2023-06-30"), ("2023-07-01", "2023-09-30"),
            ("2023-10-01", "2023-12-31"), ("2024-01-01", "2024-03-31")]


def make_facts(revenue, income=None, count=5):
    income = income or [v * 0.2 for v in revenue]

    def flow(values):
        rows = [{"start": s, "end": e, "val": v, "form": "10-Q"} for (s, e), v in zip(QUARTERS, values)]
        return {"units": {"USD": rows[:count]}}

    assets = {"units": {"USD": [{"end": e, "val": 1000.0, "form": "10-Q"} for _, e in QUARTERS][:count]}}
    return {"facts": {"us-gaap": {"Revenues": flow(revenue), "NetIncomeLoss": flow(income), "Assets": assets}}}


class FakeClient:
    # stands in for SecClient so tests never touch the network
    def __init__(self, facts_by_ticker):
        self.facts = facts_by_ticker

    def company_facts(self, ticker):
        from filings_monitor.sec_client import UnknownTicker
        if ticker not in self.facts:
            raise UnknownTicker(ticker)
        return self.facts[ticker], 1


def make_long_facts(revenue):
    # one quarter per entry, starting 2020-03-31, so long histories can be built
    from datetime import date, timedelta
    ends = []
    year, month = 2020, 3
    for _ in revenue:
        ends.append(date(year, month, 28) + timedelta(days=3 if month in (3, 12) else 2))
        month += 3
        if month > 12:
            month, year = 3, year + 1
    ends = [e.isoformat() for e in ends]
    starts = [(date.fromisoformat(e) - timedelta(days=89)).isoformat() for e in ends]
    flow = {"units": {"USD": [{"start": s, "end": e, "val": v, "form": "10-Q"} for s, e, v in zip(starts, ends, revenue)]}}
    net = {"units": {"USD": [{"start": s, "end": e, "val": v * 0.2, "form": "10-Q"} for s, e, v in zip(starts, ends, revenue)]}}
    assets = {"units": {"USD": [{"end": e, "val": 1000.0, "form": "10-Q"} for e in ends]}}
    return {"facts": {"us-gaap": {"Revenues": flow, "NetIncomeLoss": net, "Assets": assets}}}

from dataclasses import dataclass, field

DEFAULT_TICKERS = ["AAPL", "MSFT", "JPM", "XOM", "PG"]


@dataclass(frozen=True)
class Metric:
    name: str
    tags: tuple
    # "flow" covers a period of time, "instant" is a single date
    kind: str


METRICS = (
    Metric("revenue", ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenuesNetOfInterestExpense", "SalesRevenueNet"), "flow"),
    Metric("net_income", ("NetIncomeLoss",), "flow"),
    Metric("assets", ("Assets",), "instant"),
)


@dataclass(frozen=True)
class Thresholds:
    min_quarters: int = 4
    quarter_change_limit: float = 0.5
    stale_after_days: int = 200
    quarter_days: tuple = field(default=(80, 100))
    years_back: int = 1
    consecutive_days: tuple = field(default=(75, 110))

from dataclasses import dataclass
from datetime import date

import pandas as pd

from .config import METRICS, Thresholds

ERROR = "error"
WARNING = "warning"
REQUIRED = ("revenue", "net_income")


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    detail: str
    quarter_end: str = ""
    metric: str = ""


def _recent(frame, metric, limits):
    return frame[metric].dropna()


def _thin_data(frame, limits):
    # assets only feed the chart, so a short assets history is not worth failing or flagging
    for name in REQUIRED:
        count = int(frame[name].notna().sum())
        if count < limits.min_quarters:
            yield Finding("thin_data", ERROR, f"{count} quarters of {name.replace('_', ' ')} in the window, need {limits.min_quarters}", metric=name)


def _negative_revenue(frame, limits):
    for end, value in _recent(frame, "revenue", limits).items():
        if value < 0:
            yield Finding("negative_revenue", WARNING, f"Revenue is {value:,.0f}", end, "revenue")


def _income_above_revenue(frame, limits):
    revenue = _recent(frame, "revenue", limits)
    for end, value in revenue.items():
        net = frame["net_income"].get(end)
        if pd.notna(net) and net > value > 0:
            yield Finding("income_above_revenue", WARNING, "Net income is above revenue", end, "net_income")


def _days_between(first, second):
    return (date.fromisoformat(second) - date.fromisoformat(first)).days


def _large_change(frame, limits):
    # only compares back-to-back quarters; a missing quarter would make the change look bigger than it is
    low, high = limits.consecutive_days
    for metric in METRICS:
        series = _recent(frame, metric.name, limits)
        periods = list(series.items())
        for (prev_end, prev), (end, cur) in zip(periods, periods[1:]):
            if not low <= _days_between(prev_end, end) <= high or prev == 0:
                continue
            change = cur / prev - 1
            if abs(change) > limits.quarter_change_limit:
                label = metric.name.replace("_", " ").capitalize()
                yield Finding("large_change", WARNING, f"{label} moved {change:+.0%} from the prior quarter", end, metric.name)


def _stale(frame, limits, today):
    latest = frame["revenue"].dropna().index.max()
    age = (today - date.fromisoformat(latest)).days
    if age > limits.stale_after_days:
        yield Finding("stale_data", WARNING, f"Latest quarter ended {age} days ago", latest)


def validate(frame, limits=Thresholds(), today=None):
    # missing revenue or net income stops everything else, since the other rules need a usable history
    today = today or date.today()
    thin = list(_thin_data(frame, limits))
    if any(f.severity == ERROR for f in thin):
        return thin
    findings = list(thin)
    for rule in (_negative_revenue, _income_above_revenue, _large_change):
        findings += rule(frame, limits)
    findings += _stale(frame, limits, today)
    return findings

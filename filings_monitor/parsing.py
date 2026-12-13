from datetime import date

import pandas as pd

from .config import METRICS, Thresholds

ANNUAL_DAYS = (340, 380)


def _days(start, end):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def _quarterly(entry, kind, low, high):
    # quarterly values by period end; for flow metrics the fourth quarter is derived from the annual figure
    rows = [r for r in entry.get("units", {}).get("USD", []) if r.get("form") in ("10-Q", "10-K")]
    values = {}
    if kind == "instant":
        for row in rows:
            values.setdefault(row["end"], float(row["val"]))
        return values

    quarters = {}
    for row in rows:
        if "start" in row and low <= _days(row["start"], row["end"]) <= high:
            quarters.setdefault(row["end"], (row["start"], float(row["val"])))
    values = {end: val for end, (_, val) in quarters.items()}

    annual = {}
    for row in rows:
        if row.get("form") == "10-K" and "start" in row and ANNUAL_DAYS[0] <= _days(row["start"], row["end"]) <= ANNUAL_DAYS[1]:
            annual.setdefault(row["end"], (row["start"], float(row["val"])))
    for end, (start, total) in annual.items():
        if end in values:
            continue
        inside = [val for q_end, (q_start, val) in quarters.items() if q_start >= start and q_end < end]
        if len(inside) == 3:
            values[end] = total - sum(inside)
    return values


def extract_quarterly(facts, limits=Thresholds()):
    # one row per quarter end, one column per metric
    gaap = facts.get("facts", {}).get("us-gaap", {})
    low, high = limits.quarter_days
    columns = {}
    for metric in METRICS:
        candidates = {tag: _quarterly(gaap.get(tag, {}), metric.kind, low, high) for tag in metric.tags}
        candidates = {tag: vals for tag, vals in candidates.items() if vals}
        values = {}
        if candidates:
            # the tag with the most recent data wins, because companies switch tags over time
            best = max(candidates, key=lambda t: (max(candidates[t]), len(candidates[t])))
            values = dict(candidates[best])
            # a short history is extended with older quarters from the other tags
            if len(values) < 8:
                first = min(values)
                for tag in metric.tags:
                    for end, val in candidates.get(tag, {}).items():
                        if end < first and end not in values:
                            values[end] = val
        columns[metric.name] = pd.Series(values, dtype=float)
    frame = pd.DataFrame(columns).sort_index()
    frame.index.name = "quarter_end"
    return frame


def window_start(today, limits=Thresholds()):
    # the current calendar year and the previous one
    return date(today.year - limits.years_back, 1, 1).isoformat()


def apply_window(frame, today, limits=Thresholds()):
    recent = frame[frame.index >= window_start(today, limits)]
    return recent.dropna(how="all")

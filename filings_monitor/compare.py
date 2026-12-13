from datetime import date

from .config import METRICS


def _days(first, second):
    return (date.fromisoformat(second) - date.fromisoformat(first)).days


def _pct(now, before):
    return None if before in (None, 0) else now / before - 1


def quarter_changes(frame):
    # latest quarter against the prior quarter and the same quarter a year earlier, per metric
    rows = []
    for metric in METRICS:
        series = frame[metric.name].dropna()
        if series.empty:
            continue
        end, latest = series.index[-1], series.iloc[-1]
        prior = series.iloc[-2] if len(series) > 1 and 75 <= _days(series.index[-2], end) <= 110 else None
        year_ago = next((v for e, v in series.items() if 350 <= _days(e, end) <= 380), None)
        rows.append({
            "metric": metric.name,
            "quarter_end": end,
            "latest": latest,
            "prior": prior,
            "qoq": _pct(latest, prior),
            "year_ago": year_ago,
            "yoy": _pct(latest, year_ago),
        })
    return rows

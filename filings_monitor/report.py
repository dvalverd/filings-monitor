from html import escape

import pandas as pd

from .compare import quarter_changes

RULE_LABELS = {
    "thin_data": "Thin history",
    "negative_revenue": "Negative revenue",
    "income_above_revenue": "Income above revenue",
    "large_change": "Large change",
    "stale_data": "Stale data",
}
METRIC_LABELS = {"revenue": "Revenue", "net_income": "Net income", "assets": "Total assets"}


def money(value):
    if value is None or value != value:
        return "n/a"
    sign = "-" if value < 0 else ""
    value = abs(value)
    for size, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if value >= size:
            return f"{sign}${value / size:,.1f}{suffix}"
    return f"{sign}${value:,.0f}"


def percent(value):
    return "n/a" if value is None else f"{value:+.1%}"


def change(series):
    values = series.dropna()
    if len(values) < 2 or values.iloc[-2] == 0:
        return None
    return values.iloc[-1] / values.iloc[-2] - 1


def sparkline(series, width=92, height=24):
    values = series.dropna().tolist()[-8:]
    if len(values) < 2:
        return ""
    low, high = min(values), max(values)
    span = (high - low) or 1
    step = (width - 6) / (len(values) - 1)
    points = [(3 + i * step, 3 + (height - 6) * (1 - (v - low) / span)) for i, v in enumerate(values)]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    x, y = points[-1]
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f'<polyline points="{path}" fill="none" stroke="#1F2A44" stroke-width="1.3"/>'
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2" fill="#1F2A44"/></svg>'
    )


def note_for(result):
    if result.state.value == "failed":
        return escape(result.note)
    if not result.findings:
        return "No issues"
    labels = list(dict.fromkeys(RULE_LABELS.get(f.rule, f.rule) for f in result.findings))
    return f"{len(result.findings)} flagged: " + ", ".join(labels)


def watchlist_html(results):
    rows = []
    for r in results:
        failed = r.state.value == "failed"
        status = "Failed" if failed else ("Review" if r.findings else "Clean")
        company = escape(r.company) if r.company else ""
        if failed:
            cells = '<td class="num">-</td><td class="num">-</td><td class="num">-</td><td></td>'
        else:
            revenue = r.frame["revenue"].dropna()
            move = change(r.frame["revenue"])
            cells = (
                f'<td class="num">{escape(revenue.index.max())}</td>'
                f'<td class="num">{money(revenue.iloc[-1])}</td>'
                f'<td class="num">{percent(move) if move is not None else "-"}</td>'
                f'<td>{sparkline(r.frame["revenue"])}</td>'
            )
        rows.append(
            f'<tr><td><span class="tick">{escape(r.ticker)}</span><span class="co">{company}</span></td>{cells}'
            f'<td class="status {status.lower()}">{status}</td><td class="note">{note_for(r)}</td></tr>'
        )
    head = ('<tr><th>Company</th><th class="num">Latest quarter</th><th class="num">Revenue</th>'
            '<th class="num">Change</th><th>Trend</th><th>Status</th><th>Notes</th></tr>')
    return f'<table class="grid"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>'


def changes_html(results, reviews=None):
    reviews = reviews or {}
    body = []
    for r in results:
        if r.frame is None:
            continue
        rows = quarter_changes(r.frame)
        if not rows:
            continue
        for i, row in enumerate(rows):
            first = f'<td rowspan="{len(rows)}" class="grp"><span class="tick">{escape(r.ticker)}</span></td>' if i == 0 else ""
            body.append(
                f'<tr class="{"top" if i == 0 else ""}">{first}<td>{METRIC_LABELS[row["metric"]]}</td>'
                f'<td class="num">{escape(row["quarter_end"])}</td><td class="num">{money(row["latest"])}</td>'
                f'<td class="num">{money(row["prior"])}</td><td class="num">{percent(row["qoq"])}</td>'
                f'<td class="num">{money(row["year_ago"])}</td><td class="num">{percent(row["yoy"])}</td></tr>'
            )
        text = reviews.get(r.ticker)
        if text:
            body.append(f'<tr class="aire"><td colspan="8"><span class="ai-tag">AI review</span>{escape(text)}</td></tr>')
    if not body:
        return '<div class="empty">No validated companies to compare.</div>'
    head = ('<tr><th></th><th>Measure</th><th class="num">Quarter ended</th><th class="num">Latest</th>'
            '<th class="num">Prior quarter</th><th class="num">Change</th>'
            '<th class="num">Year earlier</th><th class="num">Change</th></tr>')
    return f'<table class="grid compact"><thead>{head}</thead><tbody>{"".join(body)}</tbody></table>'


def review_html(results, notes=None):
    notes = notes or {}
    items = []
    for r in results:
        for f in r.findings:
            items.append((f.rule != "large_change", r.ticker, f.quarter_end, f))
    if not items:
        return '<div class="empty">Nothing flagged in this pull.</div>'
    items.sort(key=lambda x: (x[0], x[1], x[2]))
    rows = []
    for _, ticker, quarter, f in items:
        measure = METRIC_LABELS.get(f.metric, "")
        rows.append(
            f'<tr class="top"><td><span class="tick">{escape(ticker)}</span></td>'
            f'<td>{escape(RULE_LABELS.get(f.rule, f.rule))}</td><td>{escape(measure)}</td>'
            f'<td class="num">{escape(quarter)}</td><td>{escape(f.detail)}</td></tr>'
        )
        text = notes.get((ticker, quarter, f.metric, f.rule))
        if text:
            rows.append(f'<tr class="aire"><td colspan="5"><span class="ai-tag">AI note</span>{escape(text)}</td></tr>')
    head = '<tr><th>Company</th><th>Issue</th><th>Measure</th><th class="num">Quarter ended</th><th>Detail</th></tr>'
    return f'<table class="grid compact"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>'


def export_frame(results):
    # one tidy table for the download: ticker first, whole numbers, sorted by company and quarter
    frames = [r.frame.assign(ticker=r.ticker).reset_index() for r in results if r.frame is not None]
    if not frames:
        return None
    table = pd.concat(frames)[["ticker", "quarter_end", "revenue", "net_income", "assets"]]
    for column in ("revenue", "net_income", "assets"):
        table[column] = table[column].round().astype("Int64")
    return table.sort_values(["ticker", "quarter_end"]).reset_index(drop=True)

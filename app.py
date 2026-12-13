import os
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from filings_monitor.config import DEFAULT_TICKERS
from filings_monitor.explain import DEFAULT_MODEL, explain_results, make_client, review_results
from filings_monitor.pipeline import State, run_pipeline
from filings_monitor.report import changes_html, export_frame, review_html, watchlist_html
from filings_monitor.sec_client import SecClient

st.set_page_config(page_title="Filings Monitor", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'filings_monitor' / 'style.css').read_text()}</style>", unsafe_allow_html=True)

try:
    user_agent = st.secrets["SEC_USER_AGENT"]
except Exception:
    user_agent = os.environ.get("SEC_USER_AGENT", "")
if not user_agent:
    st.error('Set SEC_USER_AGENT in the app secrets, for example: "Your Name your.email@example.com"')
    st.stop()


@st.cache_resource
def get_client(agent):
    return SecClient(agent)


# cached for an hour so the SEC is not hit on every interaction
@st.cache_data(ttl=3600, show_spinner="Pulling data from the SEC")
def load(tickers, agent):
    return run_pipeline(list(tickers), get_client(agent)), datetime.now().strftime("%b %d, %Y %H:%M")


st.markdown('<div class="masthead"><h1>Filings Monitor</h1><div class="sub">Quarterly financials from SEC EDGAR, validated on every pull</div></div>', unsafe_allow_html=True)

try:
    anthropic_key = st.secrets["ANTHROPIC_API_KEY"]
except Exception:
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "")
ai_client = make_client(anthropic_key)


# AI text is kept for each data pull so the API is not called on every click.
# Failed attempts are not kept, so they try again next time.
def get_ai(pulled_at, results):
    store = st.session_state.setdefault("ai_cache", {})
    if pulled_at in store:
        return store[pulled_at]
    errors = []
    with st.spinner("Writing review notes"):
        out = (explain_results(results, ai_client, errors=errors), review_results(results, ai_client, errors=errors), errors)
    if not errors:
        store[pulled_at] = out
    return out


if "tickers" not in st.session_state:
    st.session_state["tickers"] = tuple(DEFAULT_TICKERS)

with st.form("pull"):
    left, right = st.columns([5, 1], vertical_alignment="bottom")
    raw = left.text_input("Tickers", ", ".join(st.session_state["tickers"]), help="Comma separated, for example AAPL, MSFT, JPM")
    if right.form_submit_button("Pull data", type="primary"):
        st.session_state["tickers"] = tuple(dict.fromkeys(t.strip().upper() for t in raw.split(",") if t.strip()))
        load.clear()

results, pulled_at = load(st.session_state["tickers"], user_agent)
ok = [r for r in results if r.state == State.VALIDATED]
flagged = [r for r in ok if r.findings]
latest = max((r.frame["revenue"].dropna().index.max() for r in ok), default="n/a")

st.markdown(
    '<div class="kpis">'
    f'<div class="kpi"><div class="label">Validated</div><div class="value">{len(ok)} of {len(results)}</div></div>'
    f'<div class="kpi"><div class="label">Need review</div><div class="value">{len(flagged)}</div></div>'
    f'<div class="kpi"><div class="label">Failed</div><div class="value">{len(results) - len(ok)}</div></div>'
    f'<div class="kpi"><div class="label">Latest quarter</div><div class="value">{latest}</div></div>'
    f'<div class="kpi"><div class="label">Last pulled</div><div class="value small">{pulled_at}</div></div></div>',
    unsafe_allow_html=True,
)

notes, reviews, ai_errors = get_ai(pulled_at, results) if ai_client else ({}, {}, [])
st.markdown('<h2 class="section">Watchlist</h2>' + watchlist_html(results), unsafe_allow_html=True)
st.markdown(
    '<h2 class="section">Quarter over quarter</h2><p class="hint">Latest quarter against the prior quarter and the same quarter a year earlier.</p>'
    + changes_html(results, reviews),
    unsafe_allow_html=True,
)
st.markdown('<h2 class="section">Items to review</h2>' + review_html(results, notes), unsafe_allow_html=True)
if ai_errors:
    st.warning(f"AI text could not be written for {len(ai_errors)} item(s). First error: {ai_errors[0]}")
if ai_client:
    st.caption(f"AI text is on (model {os.environ.get('ANTHROPIC_MODEL', DEFAULT_MODEL)}). It is written by Claude from the numbers shown and can be wrong.")
else:
    st.caption("AI text is off because no ANTHROPIC_API_KEY was found.")

if ok:
    st.markdown('<h2 class="section">Growth since the first quarter shown (indexed to 100, by calendar quarter)</h2>', unsafe_allow_html=True)
    metric = st.radio("Metric", ["revenue", "net_income", "assets"], horizontal=True, label_visibility="collapsed",
                      format_func=lambda m: m.replace("_", " ").title())
    frames = []
    for r in ok:
        series = r.frame[metric].dropna()
        if len(series) and series.iloc[0] > 0:
            frames.append(pd.DataFrame({"quarter": [f"{p.year} Q{p.quarter}" for p in pd.PeriodIndex(series.index, freq="Q")], "ticker": r.ticker, "index": series / series.iloc[0] * 100}))
    if frames:
        chart = (
            alt.Chart(pd.concat(frames))
            .mark_line(point=True, strokeWidth=1.8)
            .encode(x=alt.X("quarter:O", title=None), y=alt.Y("index:Q", title=None, scale=alt.Scale(zero=False)),
                    color=alt.Color("ticker:N", title=None, scale=alt.Scale(range=["#1F2A44", "#4A6FA5", "#8FA3C4", "#555555", "#A9B2C3", "#2F4F7F"])), tooltip=["ticker", "quarter", alt.Tooltip("index:Q", format=".1f")])
            .properties(height=280, width="container")
        )
        font = "Times New Roman"
        chart = (
            chart.configure(font=font, background="#FFFFFF")
            .configure_axis(labelFont=font, titleFont=font, gridColor="#E3E6EC", domainColor="#9AA3B5", labelColor="#1F2A44")
            .configure_legend(labelFont=font, labelColor="#1F2A44")
            .configure_view(stroke=None)
        )
        st.altair_chart(chart)
    st.download_button("Download data as CSV", export_frame(ok).to_csv(index=False), "filings_data.csv", "text/csv")

st.markdown(
    '<div class="foot">Covers the current and previous calendar year. Fiscal fourth quarters are calculated as the annual figure minus the first three quarters. Flags are prompts for review, not conclusions.</div>',
    unsafe_allow_html=True,
)

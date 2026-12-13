import time
from dataclasses import dataclass, field
from datetime import date
from enum import Enum

import pandas as pd

from .config import Thresholds
from .parsing import apply_window, extract_quarterly
from .sec_client import FetchError, UnknownTicker
from .validation import ERROR, validate


class State(str, Enum):
    VALIDATED = "validated"
    FAILED = "failed"


@dataclass
class TickerResult:
    ticker: str
    state: State
    company: str = ""
    attempts: int = 0
    note: str = ""
    seconds: float = 0.0
    frame: pd.DataFrame = None
    findings: list = field(default_factory=list)


def _process(ticker, client, limits, today):
    started = time.monotonic()
    result = TickerResult(ticker, State.FAILED)
    try:
        facts, result.attempts = client.company_facts(ticker)
        result.company = facts.get("entityName", "")
        frame = apply_window(extract_quarterly(facts, limits), today, limits)
        findings = validate(frame, limits, today)
    except UnknownTicker:
        result.note = "Ticker not found in the SEC list"
    except FetchError as exc:
        result.note = str(exc)
    except Exception as exc:
        result.note = f"Unexpected error: {exc}"
    else:
        errors = [f for f in findings if f.severity == ERROR]
        if errors:
            result.note = errors[0].detail
        else:
            result.state, result.frame, result.findings = State.VALIDATED, frame, findings
    result.seconds = time.monotonic() - started
    return result


def run_pipeline(tickers, client, limits=Thresholds(), today=None):
    today = today or date.today()
    return [_process(t, client, limits, today) for t in tickers]

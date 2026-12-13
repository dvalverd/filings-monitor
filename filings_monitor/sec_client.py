import time

import requests

TICKER_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"


class UnknownTicker(Exception):
    pass


class FetchError(Exception):
    pass


class SecClient:
    def __init__(self, user_agent, session=None, tries=3, sleep=time.sleep):
        if not user_agent:
            raise ValueError("A user agent with contact details is required by the SEC")
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self.tries = tries
        self.sleep = sleep
        self._ciks = None

    def _get(self, url):
        # retries network errors, rate limits, and server errors; other statuses fail at once
        last = None
        for attempt in range(1, self.tries + 1):
            try:
                resp = self.session.get(url, timeout=20)
            except requests.RequestException as exc:
                last = str(exc)
            else:
                if resp.status_code == 200:
                    self.sleep(0.15)
                    return resp.json(), attempt
                if resp.status_code != 429 and resp.status_code < 500:
                    raise FetchError(f"SEC returned {resp.status_code}")
                last = f"SEC returned {resp.status_code}"
            if attempt < self.tries:
                self.sleep(2 ** (attempt - 1))
        raise FetchError(f"{last} after {self.tries} attempts")

    def cik_for(self, ticker):
        if self._ciks is None:
            rows, _ = self._get(TICKER_URL)
            self._ciks = {r["ticker"]: r["cik_str"] for r in rows.values()}
        if ticker not in self._ciks:
            raise UnknownTicker(ticker)
        return self._ciks[ticker]

    def company_facts(self, ticker):
        return self._get(FACTS_URL.format(cik=self.cik_for(ticker)))

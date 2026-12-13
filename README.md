# Filings Monitor

Filings Monitor pulls quarterly financials from the SEC's EDGAR API, checks them, and shows anything that looks off. It is a smaller, public version of a data pipeline. The point is to catch bad or unusual numbers and reduce time.

Live app: 
<kbd>[ Live Demo — filings-monitor-htmavjnydqj9acfmcbuydb.streamlit.app](https://filings-monitor-htmavjnydqj9acfmcbuydb.streamlit.app)</kbd>
## Running it on your computer

You need Python 3.9 or newer.

```
pip install -r requirements.txt
export SEC_USER_AGENT="Your Name your.email@example.com"
python3 -m streamlit run app.py
```

The SEC asks every program that uses its API to identify itself, so the user agent is just your name and an email address. Nothing needs to be registered. On Windows, use `set` instead of `export`.

If you want the AI notes, also set `ANTHROPIC_API_KEY` before starting. The app works without it.

## Using it

When the page opens it pulls data for AAPL, MSFT, JPM, XOM and PG, which takes a few seconds. To look at other companies, type their tickers into the box, separated by commas, and press Pull data.

Start with the watchlist at the top. Each row is one company, with its latest quarter, revenue, how revenue changed from the quarter before, a small trend line, and a status:

- Clean means nothing was flagged.
- Review means something was flagged and is listed further down.
- Failed means there was not enough data to trust, or the ticker was not found. The note says which.

Below that, the quarter over quarter table compares each company's latest quarter with the one before it and with the same quarter a year earlier, for revenue, net income and total assets.

Items to review lists every flag, with large changes first. A flag is a reason to go look at the filing, not a conclusion. A 55 percent jump in net income might be a one-time gain, a charge in the prior quarter, or a data problem, and the table cannot tell you which.

The chart at the bottom shows revenue, net income or assets indexed to 100 at the first quarter, so a small company and a large one can sit on the same axis. Companies with different fiscal calendars are lined up by calendar quarter. The CSV button downloads the validated numbers.

## What gets flagged

| Check | What happens | When |
| --- | --- | --- |
| Not enough history | Company fails | Fewer than 4 quarters of revenue or net income |
| Negative revenue | Flag | Revenue below zero |
| Income above revenue | Flag | Net income greater than revenue |
| Large change | Flag | Any measure moves more than 50 percent from the previous quarter |
| Stale data | Flag | The latest quarter ended more than 200 days ago |

Only the current and previous calendar year are looked at. Large changes are only checked between back-to-back quarters, because a missing quarter would make a normal change look bigger than it is. The limits are in `filings_monitor/config.py` and are starting points, not tuned values.

Companies do not file a standalone fourth quarter, so the app works it out as the annual figure minus the first three quarters. If one of those three is missing, the fourth quarter is left blank.

## AI notes

This small version,  it reads the flagged numbers and writes a short review. The data pull, the checks, and the page stay the same however it's extended, so you can build on top of them. For example, you could give it a tool that fetches the actual 10-Q or 10-K from EDGAR and instruct it to find and quote what the company says drove the change, or to sort flags into routine and worth checking. This repo is the public base/version to build from.

If a call fails, the page shows the error instead of quietly leaving the notes out. The default model is `claude-haiku-5-5`, and you can change it with the `ANTHROPIC_MODEL` setting.


## How the code is laid out

```
filings_monitor/
  sec_client.py   talks to the SEC, retries on network errors and rate limits
  parsing.py      turns raw SEC data into one row per quarter
  validation.py   the checks above
  pipeline.py     runs each ticker and records whether it passed or failed
  compare.py      latest quarter against the prior quarter and prior year
  explain.py      the optional Claude notes
  report.py       builds the tables on the page
  style.css       the page styling
app.py            the Streamlit page
tests/            tests that run without the network
```

## Tests

```
pip install -r requirements-dev.txt
pytest
```

The tests use made-up data and a fake SEC client, so they run offline.

## What it does not handle

- Companies that use unusual accounting tags for revenue
- Companies that recently changed their legal entity, which can leave a short history under the new name

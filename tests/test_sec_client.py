import pytest

from filings_monitor.sec_client import FetchError, SecClient


class Response:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body


class Session:
    def __init__(self, responses):
        self.responses, self.headers, self.calls = list(responses), {}, 0

    def get(self, url, timeout=None):
        self.calls += 1
        return self.responses.pop(0)


def client(responses, tries=3):
    return SecClient("Test test@example.com", Session(responses), tries=tries, sleep=lambda _: None)


def test_user_agent_required():
    with pytest.raises(ValueError):
        SecClient("")


def test_retries_server_errors_then_succeeds():
    c = client([Response(503), Response(429), Response(200, {"ok": True})])
    body, attempts = c._get("https://example.com")
    assert body == {"ok": True} and attempts == 3


def test_does_not_retry_not_found():
    c = client([Response(404)])
    with pytest.raises(FetchError):
        c._get("https://example.com")
    assert c.session.calls == 1


def test_gives_up_after_max_tries():
    c = client([Response(500)] * 3)
    with pytest.raises(FetchError):
        c._get("https://example.com")

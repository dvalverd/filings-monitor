from datetime import date

from filings_monitor.explain import reply_text, build_prompt, build_review_prompt, explain_results, make_client, review_results
from filings_monitor.pipeline import run_pipeline
from tests.helpers import FakeClient, make_facts


class Reply:
    def __init__(self, text):
        self.content = [type("Block", (), {"text": text})()]


class FakeAnthropic:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("api down")
        return Reply("  Check for an acquisition.  ")


def spike_results():
    client = FakeClient({"SPIKE": make_facts([100, 102, 104, 106, 200])})
    return run_pipeline(["SPIKE"], client, today=date(2024, 5, 1))


def test_no_key_turns_notes_off(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert make_client() is None


def test_notes_created_for_numeric_flags_only():
    results = spike_results()
    api = FakeAnthropic()
    notes = explain_results(results, api)
    expected = [f for f in results[0].findings if f.rule in {"large_change", "income_above_revenue", "negative_revenue"}]
    assert len(notes) == len(expected) == len(api.calls)
    assert all(text == "Check for an acquisition." for text in notes.values())


def test_prompt_contains_the_numbers():
    results = spike_results()
    finding = next(f for f in results[0].findings if f.rule == "large_change" and f.metric == "revenue")
    prompt = build_prompt(results[0], finding)
    assert "200" in prompt and "<data>" in prompt and "SPIKE" in prompt


def test_api_failure_leaves_notes_empty():
    assert explain_results(spike_results(), FakeAnthropic(fail=True)) == {}


def test_review_prompt_has_computed_changes():
    results = spike_results()
    prompt = build_review_prompt(results[0])
    assert "prior quarter 106" in prompt and "+88.7%" in prompt


def test_review_written_per_company():
    reviews = review_results(spike_results(), FakeAnthropic())
    assert reviews == {"SPIKE": "Check for an acquisition."}


def test_review_failure_leaves_nothing():
    assert review_results(spike_results(), FakeAnthropic(fail=True)) == {}


def test_errors_are_reported():
    errors = []
    explain_results(spike_results(), FakeAnthropic(fail=True), errors=errors)
    review_results(spike_results(), FakeAnthropic(fail=True), errors=errors)
    assert errors and "api down" in errors[0]


def test_thinking_block_before_the_answer_is_skipped():
    reply = Reply("  The answer.  ")
    reply.content.insert(0, type("ThinkingBlock", (), {"thinking": "..."})())
    assert reply_text(reply) == "The answer."


def test_reply_without_text_is_an_error():
    import pytest

    reply = Reply("x")
    reply.content = [type("ThinkingBlock", (), {"thinking": "..."})()]
    with pytest.raises(ValueError):
        reply_text(reply)

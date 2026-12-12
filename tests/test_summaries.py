import json

import pytest

from digest.models import Item
from digest.summarize import (
    LLMSummarizer,
    SummaryRejected,
    check_summary,
    extractive_summary,
    summarize,
)

SOURCE = (
    "Acme, a startup that builds AI agents for customer support, raised $40 million in a Series B round "
    "led by Northwind Ventures. The company says it now serves 1,200 businesses and plans to open an "
    "office in Berlin next year. Competitors include several larger help-desk vendors."
)


def make_item(text=SOURCE):
    return Item(title="Acme raises $40 million", url="https://x.example/a", source="Test", feed_summary=text)


class FakeLLM(LLMSummarizer):
    def __init__(self, reply):
        super().__init__("http://fake", "", "fake")
        self.reply = reply

    def __call__(self, item):
        data = json.loads(self.reply)
        if data.get("skip"):
            raise SummaryRejected("skip")
        return check_summary(data["summary"], item.title + " " + item.best_text)


def test_extractive_summary_is_short_and_from_source():
    summary = extractive_summary(SOURCE)
    assert 0 < len(summary.split()) <= 60
    assert summary.split(".")[0] in SOURCE


def test_check_summary_rejects_invented_numbers():
    with pytest.raises(SummaryRejected):
        check_summary("Acme raised $55 million.", SOURCE)
    assert check_summary("Acme raised $40 million and serves 1,200 businesses.", SOURCE)


def test_check_summary_rejects_empty_and_long():
    with pytest.raises(SummaryRejected):
        check_summary("   ", SOURCE)
    with pytest.raises(SummaryRejected):
        check_summary("word " * 100, SOURCE)


def test_good_llm_summary_is_used():
    item = make_item()
    llm = FakeLLM(json.dumps({"summary": "Acme raised $40 million to grow its AI support agents.", "skip": False}))
    assert summarize(item, llm) == "llm"
    assert "$40 million" in item.summary


def test_hallucinated_llm_summary_falls_back_to_extractive():
    item = make_item()
    llm = FakeLLM(json.dumps({"summary": "Acme raised $90 million.", "skip": False}))
    assert summarize(item, llm) == "extractive"
    assert "$90" not in item.summary


def test_paywall_page_flagged_by_model_falls_back():
    item = make_item()
    llm = FakeLLM(json.dumps({"summary": "", "skip": True}))
    assert summarize(item, llm) == "extractive"


def test_too_little_text_becomes_link_only():
    item = make_item("Short teaser.")
    assert summarize(item, None) == "link-only"
    assert item.summary == ""

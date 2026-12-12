from pathlib import Path

import pytest

from digest.feeds import FeedParseError, parse_feed
from digest.text import canonical_url, html_to_text, parse_date, split_sentences

FIXTURES = Path(__file__).parent / "fixtures"


def read(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_rss_items_and_fields():
    items = parse_feed(read("rss_sample.xml"), "Sample")
    assert len(items) == 3  # the untitled item is dropped
    first = items[0]
    assert first.title.startswith("Acme raises")
    assert first.published.year == 2026
    assert "<p>" not in first.feed_summary
    assert "1,200 businesses" in first.feed_summary


def test_content_encoded_is_preferred_over_description():
    items = parse_feed(read("rss_sample.xml"), "Sample")
    probe = next(i for i in items if "antitrust" in i.title)
    assert "data transfers" in probe.feed_summary


def test_atom_links_and_dates():
    items = parse_feed(read("atom_sample.xml"), "Another")
    assert [i.url for i in items] == [
        "https://another.example.org/2026/12/acme-funding",
        "https://another.example.org/2026/12/vpn-flaw",
    ]
    assert items[1].published.hour == 7


@pytest.mark.parametrize("payload", ["<html><body>nope</body></html>", "this is not xml", ""])
def test_bad_feeds_raise(payload):
    with pytest.raises(FeedParseError):
        parse_feed(payload, "x")


def test_canonical_url_drops_tracking_and_slashes():
    a = canonical_url("http://www.Example.com/post/?utm_source=x&id=3#top")
    b = canonical_url("https://example.com/post?id=3")
    assert a == b


def test_parse_date_handles_both_formats():
    assert parse_date("Thu, 10 Dec 2026 09:00:00 GMT").day == 10
    assert parse_date("2026-12-10T11:00:00Z").hour == 11
    assert parse_date("yesterday-ish") is None


def test_html_to_text_skips_scripts():
    markup = "<p>Hello</p><script>alert(1)</script><p>world</p>"
    assert html_to_text(markup) == "Hello\nworld"


def test_split_sentences_drops_truncated_tail_and_citations():
    text = "First full sentence about the market.[1] Second sentence is also complete here. And a third one that got cut"
    assert split_sentences(text) == [
        "First full sentence about the market.",
        "Second sentence is also complete here.",
    ]

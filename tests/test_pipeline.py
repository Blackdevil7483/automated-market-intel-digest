from datetime import datetime, timezone
from pathlib import Path

from digest import pipeline
from digest.config import Config, Source
from digest.dedupe import dedupe, similarity
from digest.fetch import FetchError
from digest.models import Item
from digest.render import render_markdown, render_plain
from digest.store import SeenStore

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)


def fake_fetch(url, **kwargs):
    if url.endswith("down"):
        raise FetchError("HTTP 503")
    return (FIXTURES / url.split("/")[-1]).read_text(encoding="utf-8")


def make_config(**overrides):
    cfg = Config(
        title="Test digest",
        sources=[
            Source("Sample", "file:///rss_sample.xml"),
            Source("Another", "file:///atom_sample.xml"),
            Source("Broken", "file:///broken.xml"),
            Source("Offline", "https://example.com/down"),
        ],
        topics={"Funding": ["raises", "series b", "funding"], "Security": ["vulnerab", "exploit", "hack"]},
        exclude=["deal of the day"],
        window_hours=72,
    )
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return cfg


def test_similar_headlines_are_merged():
    a = Item("Acme raises $40 million Series B to expand its AI support platform", "https://a/1", "A")
    b = Item("Acme lands $40M Series B for its AI customer support platform", "https://b/2", "B")
    c = Item("Regulators open antitrust probe into cloud pricing", "https://a/3", "A")
    assert similarity(a.title, b.title) > similarity(a.title, c.title)
    kept, dropped = dedupe([a, b, c])
    assert dropped == 1
    assert kept[0].duplicates == ["B"]


def test_full_run_with_failures(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "fetch", fake_fetch)
    store = SeenStore(str(tmp_path / "seen.db"))

    items, report = pipeline.run(make_config(), store, llm=None, now=NOW)

    titles = [i.title for i in items]
    assert not any("Deal of the day" in t for t in titles)          # excluded
    assert sum("Acme" in t for t in titles) == 1                     # deduped across feeds
    assert {e.source for e in report.errors} == {"Broken", "Offline"}
    assert report.filtered_out == 1 and report.duplicates == 1

    topics = {i.title: i.topic for i in items}
    assert topics["Hackers exploit unpatched VPN flaw at dozens of companies"] == "Security"

    md = render_markdown("Test digest", items, report, NOW)
    assert "also covered by Another" in md
    assert "Broken: unknown feed format" in md
    assert len(render_plain("Test digest", items)) < 4000

    # a second run must not repeat what was already sent
    store.mark(items)
    again, _ = pipeline.run(make_config(), store, llm=None, now=NOW)
    assert again == []
    store.close()


def test_time_window(monkeypatch):
    monkeypatch.setattr(pipeline, "fetch", fake_fetch)
    items, _ = pipeline.run(make_config(window_hours=12), None, llm=None, now=NOW)
    assert all(i.published >= datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc) for i in items)


def test_max_per_source(monkeypatch):
    monkeypatch.setattr(pipeline, "fetch", fake_fetch)
    items, _ = pipeline.run(make_config(max_per_source=1), None, llm=None, now=NOW)
    sources = [i.source for i in items]
    assert len(sources) == len(set(sources))

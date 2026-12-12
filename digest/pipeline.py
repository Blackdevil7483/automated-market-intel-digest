from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from .config import Config, Source
from .dedupe import dedupe
from .feeds import FeedParseError, parse_feed
from .fetch import FetchError, fetch
from .models import Item, RunReport, SourceError
from .store import SeenStore
from .summarize import LLMSummarizer, summarize
from .text import html_to_text

log = logging.getLogger(__name__)


def _load_source(source: Source) -> tuple[Source, list[Item] | SourceError]:
    try:
        return source, parse_feed(fetch(source.url), source.name)
    except (FetchError, FeedParseError) as exc:
        return source, SourceError(source.name, source.url, str(exc))


def collect(sources: list[Source], report: RunReport) -> list[Item]:
    items: list[Item] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for source, result in pool.map(_load_source, sources):
            if isinstance(result, SourceError):
                log.warning("%s: %s", source.name, result.reason)
                report.errors.append(result)
                continue
            if not result:
                report.errors.append(SourceError(source.name, source.url, "feed had no usable items"))
                continue
            log.info("%-18s %3d items", source.name, len(result))
            items.extend(result)
    report.fetched = len(items)
    return items


def _keyword_hits(text: str, keywords: list[str]) -> int:
    # match at word start, so "regulat" catches "regulation" but "ai" doesn't catch "again"
    return sum(1 for k in keywords if re.search(rf"\b{re.escape(k.strip().lower())}", text))


def assign_topic(item: Item, topics: dict[str, list[str]]) -> str:
    title = item.title.lower()
    body = item.feed_summary[:400].lower()
    best, hits = "General", 0
    for topic, keywords in topics.items():
        n = 2 * _keyword_hits(title, keywords) + _keyword_hits(body, keywords)
        if n > hits:
            best, hits = topic, n
    return best


def passes_filters(item: Item, cfg: Config) -> bool:
    text = f"{item.title} {item.feed_summary}".lower()
    if any(word in text for word in cfg.exclude):
        return False
    return not cfg.include or any(word in text for word in cfg.include)


def fill_full_text(item: Item) -> None:
    try:
        item.text = html_to_text(fetch(item.url, timeout=12, retries=1), paragraphs_only=True)
    except FetchError as exc:
        # paywalls and bot-blocks are common; the feed summary is still usable
        log.debug("full text failed for %s: %s", item.url, exc)


def run(cfg: Config, store: SeenStore | None, llm: LLMSummarizer | None,
        now: datetime | None = None) -> tuple[list[Item], RunReport]:
    now = now or datetime.now(timezone.utc)
    report = RunReport()
    cutoff = now - timedelta(hours=cfg.window_hours)

    items = collect(cfg.sources, report)
    # undated items are kept; some feeds simply don't send dates
    items = [i for i in items if i.published is None or i.published >= cutoff]

    before = len(items)
    items = [i for i in items if passes_filters(i, cfg)]
    report.filtered_out = before - len(items)

    if store:
        items = [i for i in items if store.is_new(i.url)]
    report.new = len(items)

    items, report.duplicates = dedupe(items)

    # newest first, but don't let one noisy feed take over the digest
    items.sort(key=lambda i: i.published or cutoff, reverse=True)
    per_source: dict[str, int] = {}
    picked = []
    for item in items:
        if per_source.get(item.source, 0) < cfg.max_per_source:
            per_source[item.source] = per_source.get(item.source, 0) + 1
            picked.append(item)
        if len(picked) == cfg.max_items:
            break

    full_text_sources = {s.name for s in cfg.sources if s.fetch_full_text}
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fill_full_text, [i for i in picked if i.source in full_text_sources]))

    for item in picked:
        item.topic = assign_topic(item, cfg.topics)
        engine = summarize(item, llm)
        if engine == "llm":
            report.summarized_llm += 1
        elif engine == "extractive":
            report.summarized_fallback += 1
        else:
            report.link_only += 1

    return picked, report

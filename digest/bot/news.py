"""Builds a personal digest from a chat's prefs, reusing the main pipeline pieces."""
from __future__ import annotations

import html
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..config import Config, Source
from ..dedupe import dedupe
from ..fetch import FetchError, fetch
from ..feeds import FeedParseError, parse_feed
from ..models import Item
from ..pipeline import assign_topic, fill_full_text, passes_filters
from ..summarize import summarize
from .catalog import FEEDS_BY_ID, TOPIC_EMOJI, TOPICS
from .i18n import num, t
from .prefs import Prefs

EXCLUDE = ["deal of the day", "best deals", "sponsored", "gift guide", "coupon", "تخفیف ویژه", "رپورتاژ"]
CACHE_TTL = 15 * 60
# WordPress feeds append "The post X appeared first on Y." to every excerpt
WP_FOOTER = re.compile(r"\s*The post .{0,300}? appeared first on [^.]{1,80}\.?\s*$", re.S)
PAGE_CHARS = 3300
PAGE_ITEMS = 4

_cache: dict[str, tuple[float, list[Item]]] = {}
_cache_lock = threading.Lock()


def sources_for(prefs: Prefs) -> list[Source]:
    out = [Source(f.name, f.url, f.full_text) for i in prefs.sources if (f := FEEDS_BY_ID.get(i))]
    out += [Source(c["name"], c["url"]) for c in prefs.custom if c.get("on", True)]
    return out


def _load(source: Source) -> tuple[Source, list[Item] | str]:
    with _cache_lock:
        hit = _cache.get(source.url)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return source, [_copy(i) for i in hit[1]]
    try:
        items = parse_feed(fetch(source.url, timeout=12, retries=1), source.name)
    except (FetchError, FeedParseError) as exc:
        return source, str(exc)
    with _cache_lock:
        _cache[source.url] = (time.time(), items)
    return source, [_copy(i) for i in items]


def _copy(item: Item) -> Item:
    # cached items are shared between chats, so each digest gets its own copy
    return Item(item.title, item.url, item.source, item.published, item.feed_summary, item.text)


@dataclass
class Digest:
    items: list[Item]
    sources: int
    failed: list[str]


def build(prefs: Prefs, since: datetime | None = None, now: datetime | None = None) -> Digest:
    now = now or datetime.now(timezone.utc)
    cutoff = max(since or now - timedelta(hours=24), now - timedelta(hours=48))
    sources = sources_for(prefs)

    items: list[Item] = []
    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for source, result in pool.map(_load, sources):
            if isinstance(result, str):
                failed.append(source.name)
            else:
                items.extend(result[:40])

    cfg = Config(title="", sources=sources, exclude=EXCLUDE)
    items = [i for i in items if (i.published is None or i.published >= cutoff) and passes_filters(i, cfg)]
    items, _ = dedupe(items)
    for item in items:
        item.topic = assign_topic(item, TOPICS)
        if item.topic not in TOPICS:
            item.topic = "general"
    if prefs.topics:
        items = [i for i in items if i.topic in prefs.topics]

    items.sort(key=lambda i: i.published or cutoff, reverse=True)
    # one busy feed shouldn't fill the whole digest
    cap = max(2, prefs.size // max(1, len(sources)) + 2)
    per: dict[str, int] = {}
    picked = []
    for item in items:
        if per.get(item.source, 0) < cap:
            per[item.source] = per.get(item.source, 0) + 1
            picked.append(item)
        if len(picked) == prefs.size:
            break

    full = {s.name for s in sources if s.fetch_full_text}
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fill_full_text, [i for i in picked if i.source in full]))
    for item in picked:
        summarize(item, None)
        item.summary = WP_FOOTER.sub("", item.summary).strip()
    return Digest(picked, len(sources), failed)


def _ago(lang: str, when: datetime | None, now: datetime) -> str:
    if not when:
        return ""
    mins = max(1, int((now - when).total_seconds() // 60))
    if mins < 60:
        return t(lang, "ago_min", n=mins)
    if mins < 60 * 24:
        return t(lang, "ago_hour", n=mins // 60)
    return t(lang, "ago_day", n=mins // 1440)


def _story(lang: str, n: int, item: Item, now: datetime) -> str:
    e = html.escape
    lines = [f"<b>{num(lang, n)}.</b> <a href=\"{e(item.url, quote=True)}\"><b>{e(item.title)}</b></a>"]
    if item.summary:
        summary = item.summary if len(item.summary) <= 320 else item.summary[:317].rsplit(" ", 1)[0] + "…"
        lines.append(f"<blockquote>{e(summary)}</blockquote>")
    meta = f"🔗 {e(item.source)}"
    if item.duplicates:
        meta += f" +{num(lang, len(item.duplicates))}"
    ago = _ago(lang, item.published, now)
    if ago:
        meta += f"  ·  🕒 {ago}"
    lines.append(f"<i>{meta}</i>")
    return "\n".join(lines)


def paginate(lang: str, digest: Digest, now: datetime | None = None) -> list[dict]:
    """Groups stories by topic and splits them into pages of a few stories each.
    Returns [{"topics": [...], "body": ...}] so the keyboard can jump to a topic."""
    now = now or datetime.now(timezone.utc)
    order = [k for k in TOPICS if any(i.topic == k for i in digest.items)]
    if any(i.topic == "general" for i in digest.items):
        order.append("general")

    pages: list[dict] = []
    blocks: list[str] = []
    topics: list[str] = []
    stories = 0

    def flush():
        nonlocal blocks, topics, stories
        if blocks:
            pages.append({"topics": topics, "body": "\n\n".join(blocks)})
        blocks, topics, stories = [], [], 0

    n = 0
    for topic in order:
        for item in (i for i in digest.items if i.topic == topic):
            n += 1
            story = _story(lang, n, item, now)
            size = sum(map(len, blocks)) + len(story)
            if stories >= PAGE_ITEMS or (blocks and size > PAGE_CHARS):
                flush()
            if not topics or topics[-1] != topic:
                topics.append(topic)
                blocks.append(f"{TOPIC_EMOJI[topic]} <b>{t(lang, 'topic_' + topic)}</b>\n━━━━━━━━━━━━")
            blocks.append(story)
            stories += 1
    flush()
    return pages

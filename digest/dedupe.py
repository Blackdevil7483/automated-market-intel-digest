"""Two kinds of duplicates show up in practice:
1. the same URL with different tracking params / trailing slashes
2. the same story covered by several outlets with slightly different headlines
The first is exact after normalising, the second needs a fuzzy title match."""
from __future__ import annotations

import re

from .models import Item
from .text import canonical_url

STOPWORDS = set(
    "a an the and or of to in on for with at by from is are was were be as it its this that "
    "new now how why what after over says said will can just more than into about up "
    "million billion".split()
)


def title_tokens(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    # "$40M" and "$40 million" should look the same
    words = [re.sub(r"^(\d+)(m|bn|b|k)$", r"\1", w) for w in words]
    return {w for w in words if w not in STOPWORDS and len(w) > 1}


def similarity(a: str, b: str) -> float:
    """Overlap coefficient on title keywords. Jaccard punishes the extra words
    one outlet adds ("to expand its..."), which is exactly what rewrites do.
    Titles sharing fewer than 3 keywords never count as the same story."""
    ta, tb = title_tokens(a), title_tokens(b)
    shared = len(ta & tb)
    if shared < 3:
        return 0.0
    return shared / min(len(ta), len(tb))


def dedupe(items: list[Item], threshold: float = 0.6) -> tuple[list[Item], int]:
    """Keep the first occurrence (feeds are ordered by priority in the config),
    remember where else the story appeared. Returns (unique_items, n_dropped)."""
    kept: list[Item] = []
    seen_urls: dict[str, Item] = {}
    dropped = 0

    for item in items:
        url = canonical_url(item.url)
        if url in seen_urls:
            dropped += 1
            continue

        match = next((k for k in kept if similarity(k.title, item.title) >= threshold), None)
        if match:
            if item.source != match.source and item.source not in match.duplicates:
                match.duplicates.append(item.source)
            match.duplicate_urls.append(item.url)
            # prefer the version with more text to summarise
            if len(item.best_text) > len(match.best_text):
                match.feed_summary, match.text = item.feed_summary, item.text
            seen_urls[url] = match
            dropped += 1
            continue

        seen_urls[url] = item
        kept.append(item)

    return kept, dropped

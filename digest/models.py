from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Item:
    title: str
    url: str
    source: str
    published: datetime | None = None
    feed_summary: str = ""          # whatever the feed gave us, already stripped of HTML
    text: str = ""                  # full article text, if we fetched it
    topic: str = "General"
    summary: str = ""
    summary_engine: str = ""
    duplicates: list[str] = field(default_factory=list)       # other sources that ran the story
    duplicate_urls: list[str] = field(default_factory=list)   # so they're marked as seen too

    @property
    def best_text(self) -> str:
        return self.text if len(self.text) > len(self.feed_summary) else self.feed_summary


@dataclass
class SourceError:
    source: str
    url: str
    reason: str


@dataclass
class RunReport:
    fetched: int = 0
    new: int = 0
    duplicates: int = 0
    filtered_out: int = 0
    summarized_llm: int = 0
    summarized_fallback: int = 0
    link_only: int = 0
    errors: list[SourceError] = field(default_factory=list)

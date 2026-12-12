"""Remembers which URLs were already sent, so a daily run doesn't repeat
yesterday's news."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from .text import canonical_url


class SeenStore:
    def __init__(self, path: str = "seen.db"):
        self.conn = sqlite3.connect(path)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS seen (url TEXT PRIMARY KEY, title TEXT, first_seen TEXT NOT NULL)"
        )

    def is_new(self, url: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM seen WHERE url = ?", (canonical_url(url),)).fetchone()
        return row is None

    def mark(self, items) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows = []
        for item in items:
            for url in [item.url, *item.duplicate_urls]:
                rows.append((canonical_url(url), item.title, now))
        with self.conn:
            self.conn.executemany("INSERT OR IGNORE INTO seen VALUES (?, ?, ?)", rows)

    def prune(self, days: int = 90) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        with self.conn:
            return self.conn.execute("DELETE FROM seen WHERE first_seen < ?", (cutoff,)).rowcount

    def close(self) -> None:
        self.conn.close()

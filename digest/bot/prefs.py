"""Per-chat settings, kept in SQLite next to the seen-store."""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass, field

from .catalog import DEFAULT_SOURCES


@dataclass
class Prefs:
    chat_id: int
    lang: str = "en"
    sources: list[str] = field(default_factory=list)
    custom: list[dict] = field(default_factory=list)   # [{"name": ..., "url": ...}]
    topics: list[str] = field(default_factory=list)    # empty = everything
    hour: int = 9
    tz: str = "UTC"
    size: int = 10
    active: bool = True
    weekends: bool = True
    last_sent: str = ""      # ISO timestamp of the last scheduled digest
    awaiting: str = ""       # "add_source" while we wait for a link

    @classmethod
    def new(cls, chat_id: int, language_code: str | None) -> "Prefs":
        lang = "fa" if (language_code or "").startswith("fa") else "en"
        return cls(
            chat_id=chat_id,
            lang=lang,
            sources=list(DEFAULT_SOURCES[lang]),
            tz="Asia/Tehran" if lang == "fa" else "UTC",
        )


_JSON = ("sources", "custom", "topics")


class PrefsStore:
    def __init__(self, path: str = "bot.db"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS prefs (chat_id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
        )
        self.conn.execute("CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT)")
        self.conn.commit()

    def get(self, chat_id: int) -> Prefs | None:
        with self.lock:
            row = self.conn.execute("SELECT data FROM prefs WHERE chat_id = ?", (chat_id,)).fetchone()
        if not row:
            return None
        data = json.loads(row[0])
        known = Prefs.__dataclass_fields__
        return Prefs(**{k: v for k, v in data.items() if k in known})

    def save(self, prefs: Prefs) -> None:
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO prefs VALUES (?, ?) ON CONFLICT(chat_id) DO UPDATE SET data = excluded.data",
                (prefs.chat_id, json.dumps(asdict(prefs), ensure_ascii=False)),
            )

    def all(self) -> list[Prefs]:
        with self.lock:
            ids = [r[0] for r in self.conn.execute("SELECT chat_id FROM prefs")]
        return [p for p in map(self.get, ids) if p]

    # small key/value spot for things like the uploaded banner's file_id
    def kv_get(self, key: str) -> str | None:
        with self.lock:
            row = self.conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def kv_set(self, key: str, value: str) -> None:
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO kv VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

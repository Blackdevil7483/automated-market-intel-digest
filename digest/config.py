from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


def load_dotenv(path: str | Path = ".env") -> None:
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass
class Source:
    name: str
    url: str
    fetch_full_text: bool = False


@dataclass
class Config:
    title: str
    sources: list[Source]
    topics: dict[str, list[str]] = field(default_factory=dict)
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    window_hours: int = 24
    max_items: int = 15
    max_per_source: int = 6

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        digest = data.get("digest", {})
        sources = [Source(**s) for s in data.get("sources", [])]
        if not sources:
            raise ValueError(f"{path}: no [[sources]] configured")
        filters = data.get("filters", {})
        return cls(
            title=digest.get("title", "Market digest"),
            sources=sources,
            topics=data.get("topics", {}),
            include=[k.lower() for k in filters.get("include", [])],
            exclude=[k.lower() for k in filters.get("exclude", [])],
            window_hours=int(digest.get("window_hours", 24)),
            max_items=int(digest.get("max_items", 15)),
            max_per_source=int(digest.get("max_per_source", 6)),
        )


@dataclass(frozen=True)
class Env:
    api_base: str = ""
    api_key: str = ""
    model: str = ""
    telegram_token: str = ""
    telegram_chat_id: str = ""
    slack_webhook: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_to: str = ""
    db_path: str = "seen.db"

    @classmethod
    def load(cls) -> "Env":
        load_dotenv()
        g = os.getenv
        return cls(
            api_base=g("DIGEST_API_BASE", ""),
            api_key=g("DIGEST_API_KEY", ""),
            model=g("DIGEST_MODEL", ""),
            telegram_token=g("TELEGRAM_BOT_TOKEN", ""),
            telegram_chat_id=g("TELEGRAM_CHAT_ID", ""),
            slack_webhook=g("SLACK_WEBHOOK_URL", ""),
            smtp_host=g("SMTP_HOST", ""),
            smtp_port=int(g("SMTP_PORT", "587")),
            smtp_user=g("SMTP_USER", ""),
            smtp_password=g("SMTP_PASSWORD", ""),
            email_to=g("DIGEST_EMAIL_TO", ""),
            db_path=g("DIGEST_DB", "seen.db"),
        )

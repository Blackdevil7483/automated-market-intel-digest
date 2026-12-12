"""Sources and topics a user can pick from the menu.

Every feed here was checked by hand. TechCrunch is left in even though it
sometimes answers 403 to scripts; the digest just reports it as a failed source."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Feed:
    id: str
    name: str
    url: str
    group: str
    full_text: bool = False


FEEDS = [
    Feed("verge", "The Verge", "https://www.theverge.com/rss/index.xml", "tech"),
    Feed("ars", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab", "tech"),
    Feed("wired", "Wired", "https://www.wired.com/feed/rss", "tech"),
    Feed("engadget", "Engadget", "https://www.engadget.com/rss.xml", "tech"),
    Feed("techcrunch", "TechCrunch", "https://techcrunch.com/feed/", "tech"),
    Feed("register", "The Register", "https://www.theregister.com/headlines.atom", "tech"),
    Feed("bbc", "BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml", "tech"),
    Feed("guardian", "Guardian Tech", "https://www.theguardian.com/technology/rss", "tech"),
    Feed("mittr", "MIT Technology Review", "https://www.technologyreview.com/feed/", "ai"),
    Feed("openai", "OpenAI News", "https://openai.com/news/rss.xml", "ai"),
    Feed("googleai", "Google AI Blog", "https://blog.google/technology/ai/rss/", "ai"),
    Feed("hf", "Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "ai"),
    Feed("hn", "Hacker News", "https://hnrss.org/frontpage?points=150", "community", full_text=True),
    Feed("zoomit", "زومیت", "https://www.zoomit.ir/feed/", "fa"),
    Feed("digiato", "دیجیاتو", "https://digiato.com/feed", "fa"),
]
FEEDS_BY_ID = {f.id: f for f in FEEDS}
GROUPS = ["tech", "ai", "community", "fa"]

DEFAULT_SOURCES = {
    "fa": ["zoomit", "digiato", "verge", "hn"],
    "en": ["verge", "ars", "mittr", "hn"],
}

# keywords match at the start of a word, so "regulat" also catches "regulation"
TOPICS = {
    "ai": ["ai", "openai", "anthropic", "gemini", "llm", "model", "chatgpt", "claude", "nvidia",
           "هوش مصنوعی", "مدل زبانی", "چت‌بات", "انویدیا"],
    "bigtech": ["apple", "google", "microsoft", "meta", "amazon", "samsung",
                "اپل", "گوگل", "مایکروسافت", "متا", "آمازون", "سامسونگ"],
    "security": ["breach", "hack", "vulnerab", "malware", "ransomware", "exploit", "privacy",
                 "هک", "امنیت", "بدافزار", "نشت", "حریم خصوصی"],
    "policy": ["eu", "lawsuit", "regulat", "court", "ftc", "antitrust", "sanction",
               "قانون", "دادگاه", "تحریم", "فیلتر", "رگولاتوری"],
    "startups": ["raises", "funding", "series a", "series b", "acquire", "ipo", "valuation", "startup",
                 "استارتاپ", "سرمایه‌گذاری", "خرید", "عرضه اولیه"],
    "gadgets": ["iphone", "pixel", "galaxy", "laptop", "phone", "headphone", "watch", "camera",
                "آیفون", "گوشی", "لپ‌تاپ", "ساعت هوشمند", "هدفون"],
}
TOPIC_EMOJI = {"ai": "🤖", "bigtech": "🏢", "security": "🛡", "policy": "⚖️",
               "startups": "🚀", "gadgets": "📱", "general": "🗞"}

TIMEZONES = ["Asia/Tehran", "Asia/Dubai", "Europe/Istanbul", "Europe/Berlin",
             "Europe/London", "America/New_York", "UTC"]
HOURS = [6, 7, 8, 9, 10, 12, 14, 17, 19, 21]
SIZES = [5, 10, 15, 20]
MAX_CUSTOM = 8

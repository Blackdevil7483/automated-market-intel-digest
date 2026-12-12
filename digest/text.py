"""HTML -> text, URL normalisation, date parsing. All stdlib."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = re.compile(r"^(utm_\w+|fbclid|gclid|mc_cid|mc_eid|ref|ref_src|cmpid|guccounter)$", re.I)


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "figure"}
    BLOCK = {"p", "br", "div", "li", "h1", "h2", "h3", "h4", "blockquote", "tr"}

    def __init__(self, paragraphs_only: bool = False):
        super().__init__(convert_charrefs=True)
        self.paragraphs_only = paragraphs_only
        self.parts: list[str] = []
        self._skip_depth = 0
        self._in_p = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        elif tag == "p":
            self._in_p += 1
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag == "p" and self._in_p:
            self._in_p -= 1
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self.paragraphs_only and not self._in_p:
            return
        self.parts.append(data)


def html_to_text(markup: str, paragraphs_only: bool = False) -> str:
    if not markup:
        return ""
    parser = _TextExtractor(paragraphs_only)
    try:
        parser.feed(markup)
        parser.close()
    except Exception:  # malformed HTML shouldn't take the run down
        return re.sub(r"<[^>]+>", " ", html.unescape(markup)).strip()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)]
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(("https", host, path, urlencode(query), ""))


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.strip()
    try:
        dt = parsedate_to_datetime(value)  # RSS: "Tue, 10 Jun 2025 04:00:00 GMT"
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))  # Atom
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


CITATION_RE = re.compile(r"\[\d+\]")
READ_MORE_RE = re.compile(r"(…|\.\.\.)?\s*(Read the full story|Continue reading|Read more)\b.*$", re.I)


def split_sentences(text: str, max_words: int = 45) -> list[str]:
    text = CITATION_RE.sub("", " ".join(text.split()))
    text = READ_MORE_RE.sub("", text)
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“])", text.strip())
    # feeds often cut the excerpt mid-sentence; drop the dangling tail
    if len(sentences) > 1 and not re.search(r"[.!?\"'”)]$", sentences[-1]):
        sentences.pop()
    return [s for s in sentences if len(s) > 25 and len(s.split()) <= max_words]

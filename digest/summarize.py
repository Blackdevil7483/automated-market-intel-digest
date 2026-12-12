"""Summaries + the checks that decide whether a summary is good enough to ship.

The LLM is optional. Without it we fall back to a simple extractive summary
(top-scoring sentences from the article), which is boring but never wrong."""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from .models import Item
from .text import split_sentences

log = logging.getLogger(__name__)

PROMPT = (Path(__file__).parent / "prompts" / "summarize.txt").read_text(encoding="utf-8")
MIN_SOURCE_CHARS = 160
MAX_SUMMARY_WORDS = 70
MAX_INPUT_CHARS = 6000

WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z'-]+")
NUMBER_RE = re.compile(r"\d[\d,.]*\d|\d")


class SummaryRejected(ValueError):
    pass


def extractive_summary(text: str, max_sentences: int = 2, max_words: int = 60) -> str:
    sentences = split_sentences(text)
    if not sentences:
        return ""

    freq = Counter(w.lower() for w in WORD_RE.findall(text) if len(w) > 3)
    def score(idx_sentence):
        idx, s = idx_sentence
        words = [w.lower() for w in WORD_RE.findall(s)]
        if not words:
            return 0
        lead_bonus = 1.3 if idx == 0 else 1.0  # news puts the point up front
        return lead_bonus * sum(freq[w] for w in words) / len(words)

    ranked = sorted(enumerate(sentences[:25]), key=score, reverse=True)
    chosen, words = [], 0
    for idx, sentence in ranked:
        n = len(sentence.split())
        if words + n > max_words:
            continue
        chosen.append((idx, sentence))
        words += n
        if len(chosen) == max_sentences:
            break
    return " ".join(s for _, s in sorted(chosen))


def check_summary(summary: str, source: str) -> str:
    """Reject summaries that are empty, rambling, or contain numbers that don't
    appear in the source (the most common way a model makes things up)."""
    summary = " ".join(summary.split())
    if not summary:
        raise SummaryRejected("empty summary")
    if len(summary.split()) > MAX_SUMMARY_WORDS:
        raise SummaryRejected(f"too long ({len(summary.split())} words)")
    source_numbers = {n.replace(",", "") for n in NUMBER_RE.findall(source)}
    for number in NUMBER_RE.findall(summary):
        if number.replace(",", "") not in source_numbers:
            raise SummaryRejected(f"number {number!r} not found in source")
    return summary


class LLMSummarizer:
    def __init__(self, api_base: str, api_key: str, model: str, timeout: float = 30):
        self.url = api_base.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def __call__(self, item: Item) -> str:
        source = item.best_text[:MAX_INPUT_CHARS]
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": f"Title: {item.title}\nSource: {item.source}\n\n{source}"},
            ],
        }
        req = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    content = json.load(resp)["choices"][0]["message"]["content"]
                break
            except urllib.error.HTTPError as exc:
                if exc.code != 429 and exc.code < 500:
                    raise SummaryRejected(f"LLM HTTP {exc.code}") from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                log.debug("LLM error: %s", exc)
            time.sleep(2 ** attempt)
        else:
            raise SummaryRejected("LLM unavailable")

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise SummaryRejected("LLM returned invalid JSON") from exc
        if data.get("skip"):
            raise SummaryRejected("model flagged the text as not an article")
        return check_summary(str(data.get("summary", "")), item.title + " " + source)


def summarize(item: Item, llm: LLMSummarizer | None) -> str:
    """Fills item.summary and item.summary_engine. Returns the engine used."""
    source = item.best_text
    if len(source) < MIN_SOURCE_CHARS:
        item.summary, item.summary_engine = "", "link-only"
        return item.summary_engine

    if llm:
        try:
            item.summary, item.summary_engine = llm(item), "llm"
            return "llm"
        except SummaryRejected as exc:
            log.info("%s: LLM summary rejected (%s), using extractive", item.url, exc)

    item.summary = extractive_summary(source)
    item.summary_engine = "extractive" if item.summary else "link-only"
    return item.summary_engine

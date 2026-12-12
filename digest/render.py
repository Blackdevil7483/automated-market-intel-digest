from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from .models import Item, RunReport


def _when(item: Item) -> str:
    return item.published.strftime("%b %d, %H:%M UTC") if item.published else "date unknown"


def render_markdown(title: str, items: list[Item], report: RunReport, generated: datetime) -> str:
    lines = [f"# {title}", f"_{generated.strftime('%A, %B %d, %Y')} · {len(items)} stories_", ""]

    if not items:
        lines += ["Nothing new in this window.", ""]

    by_topic: dict[str, list[Item]] = defaultdict(list)
    for item in items:
        by_topic[item.topic].append(item)

    # "General" goes last, everything else alphabetically
    for topic in sorted(by_topic, key=lambda t: (t == "General", t)):
        lines += [f"## {topic}", ""]
        for item in by_topic[topic]:
            lines.append(f"**[{item.title}]({item.url})**  ")
            meta = f"{item.source} · {_when(item)}"
            if item.duplicates:
                meta += f" · also covered by {', '.join(item.duplicates)}"
            lines.append(f"<sub>{meta}</sub>")
            lines.append("")
            if item.summary:
                lines += [item.summary, ""]

    lines += ["---", "", "<details><summary>Run report</summary>", ""]
    lines.append(
        f"Fetched {report.fetched} items · {report.new} new · {report.duplicates} duplicates removed · "
        f"{report.filtered_out} filtered out  "
    )
    lines.append(
        f"Summaries: {report.summarized_llm} LLM · {report.summarized_fallback} extractive · "
        f"{report.link_only} link-only"
    )
    if report.errors:
        lines += ["", "Sources that failed this run:", ""]
        lines += [f"- {e.source}: {e.reason}" for e in report.errors]
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def render_plain(title: str, items: list[Item], limit: int = 3900) -> str:
    """Short text version for Telegram / Slack, which have message size limits."""
    out = [title, ""]
    for item in items:
        entry = f"• {item.title}\n{item.url}\n"
        if item.summary:
            entry = f"• {item.title}\n{item.summary}\n{item.url}\n"
        if sum(len(x) for x in out) + len(entry) > limit:
            out.append(f"…and {len(items) - (len(out) - 2)} more in the full digest.")
            break
        out.append(entry)
    return "\n".join(out)

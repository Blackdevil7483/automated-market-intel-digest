"""RSS 2.0 / Atom parsing with ElementTree. Real-world feeds are messy, so this
is deliberately forgiving: anything without a title and link is skipped."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from .models import Item
from .text import html_to_text, parse_date

ATOM = "{http://www.w3.org/2005/Atom}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
DC_DATE = "{http://purl.org/dc/elements/1.1/}date"


class FeedParseError(Exception):
    pass


def _text(el, path: str) -> str:
    found = el.find(path)
    return (found.text or "").strip() if found is not None and found.text else ""


def _atom_link(entry) -> str:
    for link in entry.findall(f"{ATOM}link"):
        if link.get("rel", "alternate") == "alternate" and link.get("href"):
            return link.get("href")
    first = entry.find(f"{ATOM}link")
    return first.get("href", "") if first is not None else ""


def parse_feed(xml_text: str, source: str) -> list[Item]:
    try:
        root = ET.fromstring(xml_text.lstrip("\ufeff \n\r\t"))
    except ET.ParseError as exc:
        raise FeedParseError(f"not valid XML ({exc})") from exc

    items: list[Item] = []
    if root.tag == f"{ATOM}feed":
        for entry in root.findall(f"{ATOM}entry"):
            body = _text(entry, f"{ATOM}content") or _text(entry, f"{ATOM}summary")
            items.append(Item(
                title=html_to_text(_text(entry, f"{ATOM}title")),
                url=_atom_link(entry),
                source=source,
                published=parse_date(_text(entry, f"{ATOM}published") or _text(entry, f"{ATOM}updated")),
                feed_summary=html_to_text(body),
            ))
    elif root.tag == "rss" or root.find("channel") is not None:
        for node in root.iter("item"):
            body = _text(node, CONTENT) or _text(node, "description")
            items.append(Item(
                title=html_to_text(_text(node, "title")),
                url=_text(node, "link") or _text(node, "guid"),
                source=source,
                published=parse_date(_text(node, "pubDate") or _text(node, DC_DATE)),
                feed_summary=html_to_text(body),
            ))
    else:
        raise FeedParseError(f"unknown feed format <{root.tag}>")

    return [it for it in items if it.title and it.url.startswith("http")]

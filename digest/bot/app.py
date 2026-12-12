"""Menu-driven Telegram bot: each chat picks its own sources, topics and delivery time.

Everything happens through inline buttons, and screens are edited in place so the
chat doesn't fill up with old menus."""
from __future__ import annotations

import html
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from ..feeds import FeedParseError, parse_feed
from ..fetch import FetchError, fetch
from . import news
from .catalog import FEEDS, FEEDS_BY_ID, GROUPS, HOURS, MAX_CUSTOM, SIZES, TIMEZONES, TOPIC_EMOJI, TOPICS
from .i18n import num, t
from .prefs import Prefs, PrefsStore
from .telegram import Telegram, TelegramError

log = logging.getLogger(__name__)

BANNER = Path(__file__).resolve().parents[2] / "assets" / "banner.jpg"
NO_PREVIEW = {"is_disabled": True}


def zone(name: str):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:  # no tz database (e.g. Windows without tzdata): fall back to UTC
        return timezone.utc


def btn(text: str, data: str) -> dict:
    return {"text": text, "callback_data": data}


def hour_label(lang: str, h: int) -> str:
    return num(lang, f"{h:02d}:00")


class Bot:
    def __init__(self, api: Telegram, store: PrefsStore):
        self.api = api
        self.store = store
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.offset = 0
        self._locks: dict[int, threading.Lock] = {}

    # ---------- plumbing ----------

    def prefs(self, chat: dict, user: dict | None = None) -> Prefs:
        p = self.store.get(chat["id"])
        if p is None:
            p = Prefs.new(chat["id"], (user or {}).get("language_code"))
            self.store.save(p)
        return p

    def show(self, chat_id: int, text: str, keyboard: list[list[dict]], message: dict | None = None) -> dict:
        """Edit the message the button sits on when we can, otherwise send a new one."""
        markup = {"inline_keyboard": keyboard}
        if message and "text" in message:
            try:
                return self.api.call(
                    "editMessageText", chat_id=chat_id, message_id=message["message_id"], text=text,
                    parse_mode="HTML", reply_markup=markup, link_preview_options=NO_PREVIEW,
                )
            except TelegramError as exc:
                if "not modified" in exc.description:
                    return message
                log.debug("edit failed, sending instead: %s", exc)
        return self.api.call(
            "sendMessage", chat_id=chat_id, text=text, parse_mode="HTML",
            reply_markup=markup, link_preview_options=NO_PREVIEW,
        )

    def toast(self, callback_id: str, text: str = "", alert: bool = False) -> None:
        try:
            self.api.call("answerCallbackQuery", callback_query_id=callback_id, text=text or None,
                          show_alert=alert or None)
        except TelegramError:
            pass  # too late to answer, not worth failing over

    # ---------- screens ----------

    def schedule_text(self, p: Prefs) -> str:
        if not p.active:
            return t(p.lang, "off")
        key = "daily_at" if p.weekends else "weekdays_at"
        return t(p.lang, key, hour=hour_label(p.lang, p.hour))

    def menu_keyboard(self, p: Prefs) -> list[list[dict]]:
        L = p.lang
        return [
            [btn(t(L, "btn_digest"), "d")],
            [btn(t(L, "btn_sources"), "s"), btn(t(L, "btn_topics"), "t")],
            [btn(t(L, "btn_settings"), "g"), btn(t(L, "btn_help"), "h")],
        ]

    def menu(self, p: Prefs, message=None):
        n_sources = len(p.sources) + sum(1 for c in p.custom if c.get("on", True))
        topics = (", ".join(t(p.lang, "topic_" + k) for k in p.topics) if p.topics else t(p.lang, "all"))
        text = t(p.lang, "menu", sources=n_sources, topics=topics, schedule=self.schedule_text(p))
        return self.show(p.chat_id, text, self.menu_keyboard(p), message)

    def welcome(self, p: Prefs, name: str):
        caption = t(p.lang, "welcome", name=html.escape(name or "👋"))
        markup = {"inline_keyboard": self.menu_keyboard(p)}
        file_id = self.store.kv_get("banner_file_id")
        try:
            if file_id:
                return self.api.call("sendPhoto", chat_id=p.chat_id, photo=file_id, caption=caption,
                                     parse_mode="HTML", reply_markup=markup)
            if BANNER.exists():
                sent = self.api.upload("sendPhoto", "photo", str(BANNER), chat_id=str(p.chat_id),
                                       caption=caption, parse_mode="HTML", reply_markup=markup)
                self.store.kv_set("banner_file_id", sent["photo"][-1]["file_id"])
                return sent
        except TelegramError as exc:
            log.warning("banner failed: %s", exc)
        return self.show(p.chat_id, caption, self.menu_keyboard(p))

    def sources(self, p: Prefs, message=None):
        L = p.lang
        kb: list[list[dict]] = []
        for group in GROUPS:
            kb.append([btn(f"— {t(L, 'group_' + group)} —", "x")])
            row = []
            for f in (f for f in FEEDS if f.group == group):
                mark = "✅" if f.id in p.sources else "▫️"
                row.append(btn(f"{mark} {f.name}", f"st:{f.id}"))
                if len(row) == 2:
                    kb.append(row)
                    row = []
            if row:
                kb.append(row)
        if p.custom:
            kb.append([btn(f"— {t(L, 'group_custom')} —", "x")])
            for i, c in enumerate(p.custom):
                mark = "✅" if c.get("on", True) else "▫️"
                kb.append([btn(f"{mark} {c['name']}", f"sc:{i}"), btn("🗑", f"sx:{i}")])
        kb.append([btn(t(L, "btn_add_source"), "sa")])
        kb.append([btn(t(L, "btn_back"), "m")])
        return self.show(p.chat_id, t(L, "sources"), kb, message)

    def topics(self, p: Prefs, message=None):
        L = p.lang
        kb, row = [], []
        for key in TOPICS:
            mark = "✅" if key in p.topics else "▫️"
            row.append(btn(f"{mark} {TOPIC_EMOJI[key]} {t(L, 'topic_' + key)}", f"tt:{key}"))
            if len(row) == 2:
                kb.append(row)
                row = []
        if row:
            kb.append(row)
        everything = "✅" if not p.topics else "▫️"
        kb.append([btn(f"{everything} 🌈 {t(L, 'all').capitalize()}", "ta")])
        kb.append([btn(t(L, "btn_back"), "m")])
        return self.show(p.chat_id, t(L, "topics"), kb, message)

    def settings(self, p: Prefs, message=None):
        L = p.lang
        on, off = t(L, "on"), t(L, "off")
        text = t(L, "settings", hour=hour_label(L, p.hour), tz=p.tz, size=t(L, "stories", n=p.size),
                 active=on if p.active else off, weekends=on if p.weekends else off)
        kb = [
            [btn(t(L, "btn_lang"), "gl")],
            [btn(t(L, "btn_hour"), "gh"), btn(t(L, "btn_tz"), "gz")],
            [btn(t(L, "btn_size"), "gs")],
            [btn(t(L, "btn_active_on" if p.active else "btn_active_off"), "ga")],
            [btn(t(L, "btn_weekends_on" if p.weekends else "btn_weekends_off"), "gw")],
            [btn(t(L, "btn_back"), "m")],
        ]
        return self.show(p.chat_id, text, kb, message)

    def picker(self, p: Prefs, kind: str, message=None):
        L = p.lang
        if kind == "h":
            options = [(f"{'● ' if h == p.hour else ''}{hour_label(L, h)}", f"gh:{h}") for h in HOURS]
            per_row, title = 5, "pick_hour"
        elif kind == "z":
            options = [(f"{'● ' if z == p.tz else ''}{z.split('/')[-1].replace('_', ' ')}", f"gz:{i}")
                       for i, z in enumerate(TIMEZONES)]
            per_row, title = 2, "pick_tz"
        else:
            options = [(f"{'● ' if s == p.size else ''}{num(L, s)}", f"gs:{s}") for s in SIZES]
            per_row, title = 4, "pick_size"
        kb = [[btn(a, b) for a, b in options[i:i + per_row]] for i in range(0, len(options), per_row)]
        kb.append([btn(t(L, "btn_back"), "g")])
        return self.show(p.chat_id, t(L, title), kb, message)

    def help(self, p: Prefs, message=None):
        return self.show(p.chat_id, t(p.lang, "help"), [[btn(t(p.lang, "btn_back"), "m")]], message)

    # ---------- digest ----------

    def start_digest(self, p: Prefs, message=None, scheduled: bool = False):
        L = p.lang
        frames = ["▰▱▱▱▱▱▱", "▰▰▰▱▱▱▱", "▰▰▰▰▰▱▱"]
        msg = self.show(p.chat_id, t(L, "building", bar=frames[0]), [], message)
        done = threading.Event()

        def animate():
            for frame in frames[1:]:
                if done.wait(1.2):
                    return
                try:
                    self.api.call("editMessageText", chat_id=p.chat_id, message_id=msg["message_id"],
                                  text=t(L, "building", bar=frame), parse_mode="HTML")
                except TelegramError:
                    return

        threading.Thread(target=animate, daemon=True).start()
        since = None
        if scheduled and p.last_sent:
            since = datetime.fromisoformat(p.last_sent)
        try:
            digest = news.build(p, since=since)
        finally:
            done.set()
        pages = news.paginate(L, digest)
        date = datetime.now(zone(p.tz)).strftime("%Y/%m/%d")
        head = t(L, "digest_head", date=num(L, date), n=len(digest.items), s=digest.sources)
        if scheduled:
            head = t(L, "scheduled_head") + "\n" + head
        if digest.failed:
            head += "\n" + t(L, "failed_sources", names=html.escape(", ".join(digest.failed)))
        self.store.kv_set(f"digest:{p.chat_id}", json.dumps({"head": head, "pages": pages}, ensure_ascii=False))
        self.page(p, 0, msg)

    def page(self, p: Prefs, i: int, message=None):
        L = p.lang
        raw = self.store.kv_get(f"digest:{p.chat_id}")
        data = json.loads(raw) if raw else {"head": "", "pages": []}
        pages = data["pages"]
        if not pages:
            kb = [[btn(t(L, "btn_refresh"), "d"), btn(t(L, "btn_home"), "m")]]
            return self.show(p.chat_id, t(L, "empty"), kb, message)
        i = max(0, min(i, len(pages) - 1))
        text = f"{data['head']}\n\n{pages[i]['body']}"
        nav = [
            btn("◀️" if i > 0 else "·", f"dp:{i - 1}" if i > 0 else "x"),
            btn(f"{num(L, i + 1)} / {num(L, len(pages))}", "x"),
            btn("▶️" if i < len(pages) - 1 else "·", f"dp:{i + 1}" if i < len(pages) - 1 else "x"),
        ]
        chips, seen = [], set()
        for j, pg in enumerate(pages):
            for topic in pg["topics"]:
                if topic not in seen:
                    seen.add(topic)
                    current = topic in pages[i]["topics"]
                    chips.append(btn(("• " if current else "") + TOPIC_EMOJI[topic], f"dp:{j}"))
        kb = [nav]
        if len(chips) > 1:
            kb.append(chips[:7])
        kb.append([btn(t(L, "btn_refresh"), "d"), btn(t(L, "btn_home"), "m")])
        return self.show(p.chat_id, text, kb, message)

    # ---------- adding a feed ----------

    def ask_source(self, p: Prefs, message=None):
        if len(p.custom) >= MAX_CUSTOM:
            return self.show(p.chat_id, t(p.lang, "source_limit", n=MAX_CUSTOM),
                             [[btn(t(p.lang, "btn_back"), "s")]], message)
        p.awaiting = "add_source"
        self.store.save(p)
        return self.show(p.chat_id, t(p.lang, "ask_source"), [[btn(t(p.lang, "btn_cancel"), "cx")]], message)

    def add_source(self, p: Prefs, text: str):
        L = p.lang
        url = text.strip().split()[0] if text.strip() else ""
        if not urlparse(url).scheme:
            url = "https://" + url
        cancel = [[btn(t(L, "btn_cancel"), "cx")]]
        if any(c["url"] == url for c in p.custom) or any(f.url == url for f in FEEDS):
            return self.show(p.chat_id, t(L, "source_dup"), cancel)
        msg = self.show(p.chat_id, t(L, "checking"), [])
        try:
            items = parse_feed(fetch(url, timeout=12, retries=1), "custom")
            if not items:
                raise FeedParseError("no items")
        except (FetchError, FeedParseError, ValueError) as exc:
            return self.show(p.chat_id, t(L, "source_bad", reason=html.escape(str(exc)[:60])), cancel, msg)
        name = urlparse(url).netloc.removeprefix("www.") or url
        p.custom.append({"name": name, "url": url, "on": True})
        p.awaiting = ""
        self.store.save(p)
        self.show(p.chat_id, t(L, "source_added", name=html.escape(name), count=len(items)), [], msg)
        self.sources(p)

    # ---------- dispatch ----------

    def on_message(self, msg: dict):
        chat, text = msg["chat"], msg.get("text", "")
        p = self.prefs(chat, msg.get("from"))
        command = text.split()[0].split("@")[0].lower() if text.startswith("/") else ""
        if command:
            p.awaiting = ""
            self.store.save(p)
        if command == "/start":
            return self.welcome(p, msg.get("from", {}).get("first_name", ""))
        if command == "/menu":
            return self.menu(p)
        if command == "/digest":
            return self.start_digest(p)
        if command == "/sources":
            return self.sources(p)
        if command == "/topics":
            return self.topics(p)
        if command == "/settings":
            return self.settings(p)
        if command == "/help":
            return self.help(p)
        if p.awaiting == "add_source" and text:
            return self.add_source(p, text)
        return self.menu(p)

    def on_callback(self, cb: dict):
        message = cb.get("message")
        if not message:
            return self.toast(cb["id"])
        p = self.prefs(message["chat"], cb.get("from"))
        data = cb.get("data", "")
        action, _, arg = data.partition(":")
        note = ""

        if action == "x":
            return self.toast(cb["id"])
        if action == "d":
            self.toast(cb["id"])
            return self.start_digest(p, message)
        if action == "dp":
            self.toast(cb["id"])
            return self.page(p, int(arg), message)

        if action == "st" and arg in FEEDS_BY_ID:
            if arg in p.sources:
                if len(p.sources) + sum(c.get("on", True) for c in p.custom) == 1:
                    return self.toast(cb["id"], t(p.lang, "need_one"), alert=True)
                p.sources.remove(arg)
            else:
                p.sources.append(arg)
        elif action == "sc" and arg.isdigit() and int(arg) < len(p.custom):
            c = p.custom[int(arg)]
            c["on"] = not c.get("on", True)
        elif action == "sx" and arg.isdigit() and int(arg) < len(p.custom):
            p.custom.pop(int(arg))
        elif action == "tt" and arg in TOPICS:
            p.topics.remove(arg) if arg in p.topics else p.topics.append(arg)
        elif action == "ta":
            p.topics = []
        elif action == "cx":
            p.awaiting = ""
        elif action == "gl":
            p.lang = "en" if p.lang == "fa" else "fa"
        elif action == "gh" and arg:
            p.hour, note = int(arg), "saved"
        elif action == "gz" and arg:
            p.tz, note = TIMEZONES[int(arg)], "saved"
        elif action == "gs" and arg:
            p.size, note = int(arg), "saved"
        elif action == "ga":
            p.active = not p.active
        elif action == "gw":
            p.weekends = not p.weekends
        self.store.save(p)
        self.toast(cb["id"], t(p.lang, note) if note else "")

        if action in ("st", "sc", "sx", "cx"):
            return self.sources(p, message)
        if action == "sa":
            return self.ask_source(p, message)
        if action in ("t", "tt", "ta"):
            return self.topics(p, message)
        if action == "gh" and not arg:
            return self.picker(p, "h", message)
        if action == "gz" and not arg:
            return self.picker(p, "z", message)
        if action == "gs" and not arg:
            return self.picker(p, "s", message)
        if action in ("g", "gl", "gh", "gz", "gs", "ga", "gw"):
            return self.settings(p, message)
        if action == "h":
            return self.help(p, message)
        if action == "s":
            return self.sources(p, message)
        return self.menu(p, message)

    def _chat_lock(self, update: dict) -> threading.Lock:
        src = update.get("callback_query", {}).get("message") or update.get("message") or {}
        chat_id = src.get("chat", {}).get("id", 0)
        return self._locks.setdefault(chat_id, threading.Lock())

    def handle(self, update: dict):
        # one update per chat at a time, so quick double-taps don't race on the prefs
        with self._chat_lock(update):
            self._handle(update)

    def _handle(self, update: dict):
        try:
            if "callback_query" in update:
                self.on_callback(update["callback_query"])
            elif "message" in update and update["message"]["chat"]["type"] == "private":
                self.on_message(update["message"])
        except Exception:
            log.exception("update %s failed", update.get("update_id"))

    # ---------- loops ----------

    def due(self, p: Prefs, now: datetime) -> bool:
        if not p.active:
            return False
        local = now.astimezone(zone(p.tz))
        if local.hour != p.hour or (not p.weekends and local.weekday() >= 5):
            return False
        if p.last_sent:
            last = datetime.fromisoformat(p.last_sent).astimezone(zone(p.tz))
            if last.date() == local.date():
                return False
        return True

    def send_scheduled(self):
        now = datetime.now(timezone.utc)
        for p in self.store.all():
            if self.due(p, now):
                try:
                    self.start_digest(p, scheduled=True)
                    p.last_sent = now.isoformat(timespec="seconds")
                    self.store.save(p)
                except TelegramError as exc:
                    log.warning("scheduled digest to %s failed: %s", p.chat_id, exc)
                    if exc.code == 403:  # user blocked the bot
                        p.active = False
                        self.store.save(p)

    def scheduler(self, stop: threading.Event):
        while not stop.wait(30):
            try:
                self.send_scheduled()
            except Exception:
                log.exception("scheduler tick failed")

    def poll(self, stop: threading.Event):
        while not stop.is_set():
            try:
                updates = self.api.call("getUpdates", http_timeout=50, timeout=40, offset=self.offset,
                                        allowed_updates=["message", "callback_query"])
            except TelegramError as exc:
                log.warning("getUpdates: %s", exc)
                time.sleep(3)
                continue
            for update in updates:
                self.offset = update["update_id"] + 1
                self.pool.submit(self.handle, update)

"""Bot menus against a fake Telegram API: no network, no token."""
from datetime import datetime, timezone

import pytest

from digest.bot import news
from digest.bot.app import Bot
from digest.bot.prefs import Prefs, PrefsStore
from digest.models import Item


class FakeAPI:
    def __init__(self):
        self.calls = []
        self.next_id = 100

    def call(self, method, http_timeout=30, **params):
        self.calls.append((method, params))
        self.next_id += 1
        return {"message_id": self.next_id, "text": params.get("text", ""), "photo": [{"file_id": "F"}]}

    def upload(self, method, field, path, **params):
        return self.call(method, **params)

    def last(self, method):
        return next(p for m, p in reversed(self.calls) if m == method)


@pytest.fixture
def bot(tmp_path):
    return Bot(FakeAPI(), PrefsStore(str(tmp_path / "bot.db")))


def message(text, lang="fa"):
    return {"message": {"message_id": 1, "text": text, "chat": {"id": 7, "type": "private"},
                        "from": {"first_name": "Ali", "language_code": lang}}}


def tap(data, text="menu"):
    return {"callback_query": {"id": "q", "data": data, "from": {"language_code": "fa"},
                               "message": {"message_id": 5, "text": text, "chat": {"id": 7, "type": "private"}}}}


def buttons(params):
    return [b["callback_data"] for row in params["reply_markup"]["inline_keyboard"] for b in row]


def test_start_creates_prefs_in_users_language(bot):
    bot.handle(message("/start"))
    p = bot.store.get(7)
    assert p.lang == "fa" and p.tz == "Asia/Tehran"
    assert "zoomit" in p.sources
    assert "d" in buttons(bot.api.last("sendPhoto"))


def test_english_user_gets_english(bot):
    bot.handle(message("/start", lang="en"))
    assert "Welcome" in bot.api.last("sendPhoto")["caption"]


def test_menu_screens_edit_in_place(bot):
    bot.handle(message("/start"))
    bot.handle(tap("s"))
    method, params = bot.api.calls[-1]
    assert method == "editMessageText" and params["message_id"] == 5
    assert "st:verge" in buttons(params)


def test_toggle_source_and_keep_at_least_one(bot):
    bot.handle(message("/start"))
    bot.handle(tap("st:wired"))
    assert "wired" in bot.store.get(7).sources
    p = bot.store.get(7)
    p.sources = ["wired"]
    bot.store.save(p)
    bot.handle(tap("st:wired"))
    assert bot.store.get(7).sources == ["wired"]
    assert bot.api.last("answerCallbackQuery").get("show_alert")


def test_settings_pickers(bot):
    bot.handle(message("/start"))
    bot.handle(tap("gh:7"))
    bot.handle(tap("gs:5"))
    bot.handle(tap("gl"))
    p = bot.store.get(7)
    assert (p.hour, p.size, p.lang) == (7, 5, "en")


def test_topics_toggle_and_reset(bot):
    bot.handle(message("/start"))
    bot.handle(tap("tt:ai"))
    bot.handle(tap("tt:security"))
    assert bot.store.get(7).topics == ["ai", "security"]
    bot.handle(tap("ta"))
    assert bot.store.get(7).topics == []


def test_add_custom_feed(bot, monkeypatch):
    monkeypatch.setattr("digest.bot.app.fetch", lambda url, **kw: "xml")
    monkeypatch.setattr("digest.bot.app.parse_feed", lambda xml, name: [Item("a", "https://x/1", name)])
    bot.handle(message("/start"))
    bot.handle(tap("sa"))
    assert bot.store.get(7).awaiting == "add_source"
    bot.handle(message("blog.example.com/feed"))
    p = bot.store.get(7)
    assert p.custom == [{"name": "blog.example.com", "url": "https://blog.example.com/feed", "on": True}]
    assert p.awaiting == ""


def test_digest_pages_and_navigation(bot, monkeypatch):
    now = datetime.now(timezone.utc)
    items = [Item(f"OpenAI ships model {i}", f"https://n/{i}", "The Verge", now, "x " * 30) for i in range(6)]
    monkeypatch.setattr(news, "build", lambda p, since=None: news.Digest(items, 4, ["TechCrunch"]))
    for i in items:
        i.topic = "ai"
    bot.handle(message("/start"))
    bot.handle(tap("d"))
    text = bot.api.last("editMessageText")["text"]
    assert "TechCrunch" in text and "OpenAI ships model 0" in text
    bot.handle(tap("dp:1"))
    assert "OpenAI ships model 5" in bot.api.last("editMessageText")["text"]


def test_due_respects_hour_timezone_and_weekends():
    p = Prefs(chat_id=1, hour=9, tz="Asia/Tehran", weekends=False)
    bot = Bot(FakeAPI(), PrefsStore(":memory:"))
    monday_9_tehran = datetime(2026, 12, 14, 5, 30, tzinfo=timezone.utc)
    saturday_9_tehran = datetime(2026, 12, 12, 5, 30, tzinfo=timezone.utc)
    assert bot.due(p, monday_9_tehran)
    assert not bot.due(p, saturday_9_tehran)
    p.last_sent = monday_9_tehran.isoformat()
    assert not bot.due(p, monday_9_tehran)


def test_wordpress_footer_is_stripped():
    text = "Real summary here. The post Something appeared first on Digiato."
    assert news.WP_FOOTER.sub("", text).strip() == "Real summary here."

"""UI text in Persian and English. News itself stays in the language of its source."""
from __future__ import annotations

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

STRINGS = {
    "fa": {
        "welcome": "<b>📰 به مارکت دایجست خوش اومدی، {name}!</b>\n\n"
                   "هر روز مهم‌ترین خبرهای فناوری و هوش مصنوعی رو از منابعی که خودت انتخاب می‌کنی "
                   "جمع می‌کنم، تکراری‌ها رو یکی می‌کنم و سر ساعت می‌فرستم.\n\n"
                   "از منوی زیر شروع کن 👇",
        "menu": "<b>🏠 منوی اصلی</b>\n\n"
                "📚 منابع: <b>{sources}</b>\n"
                "🏷 موضوع‌ها: <b>{topics}</b>\n"
                "⏰ ارسال: <b>{schedule}</b>",
        "all": "همه",
        "off": "خاموش",
        "daily_at": "هر روز ساعت {hour}",
        "weekdays_at": "روزهای کاری ساعت {hour}",
        "btn_digest": "📰 خلاصهٔ امروز",
        "btn_sources": "📚 منابع",
        "btn_topics": "🏷 موضوع‌ها",
        "btn_settings": "⚙️ تنظیمات",
        "btn_help": "❓ راهنما",
        "btn_back": "‹ بازگشت",
        "btn_home": "🏠 منو",
        "btn_refresh": "🔄 تازه‌سازی",
        "sources": "<b>📚 منابع خبری</b>\n\nروی هر منبع بزن تا روشن یا خاموش بشه. "
                   "می‌تونی لینک RSS هر سایتی رو هم اضافه کنی.",
        "group_tech": "🌐 فناوری",
        "group_ai": "🤖 هوش مصنوعی",
        "group_community": "💬 جامعه",
        "group_fa": "🇮🇷 فارسی",
        "group_custom": "⭐️ منابع خودت",
        "btn_add_source": "➕ افزودن لینک RSS",
        "ask_source": "<b>➕ افزودن منبع</b>\n\nلینک RSS یا Atom سایت رو بفرست.\n"
                      "مثال: <code>https://example.com/feed</code>",
        "btn_cancel": "✖️ انصراف",
        "checking": "⏳ دارم لینک رو بررسی می‌کنم…",
        "source_added": "✅ <b>{name}</b> اضافه شد ({count} خبر پیدا شد).",
        "source_bad": "⚠️ این لینک فید معتبری نیست ({reason}). یه لینک دیگه بفرست یا انصراف بزن.",
        "source_dup": "این منبع از قبل توی لیستت هست.",
        "source_limit": "حداکثر {n} منبع شخصی می‌تونی داشته باشی.",
        "need_one": "حداقل یه منبع باید روشن بمونه.",
        "topics": "<b>🏷 موضوع‌ها</b>\n\nفقط خبرهای موضوع‌های تیک‌خورده رو می‌فرستم. "
                  "اگه هیچ‌کدوم تیک نخوره، همه چیز میاد.",
        "topic_ai": "هوش مصنوعی",
        "topic_bigtech": "غول‌های فناوری",
        "topic_security": "امنیت",
        "topic_policy": "قانون و سیاست",
        "topic_startups": "استارتاپ و سرمایه",
        "topic_gadgets": "گجت‌ها",
        "topic_general": "سایر خبرها",
        "settings": "<b>⚙️ تنظیمات</b>\n\n"
                    "🌐 زبان: <b>فارسی</b>\n"
                    "⏰ ساعت ارسال: <b>{hour}</b>\n"
                    "🌍 منطقهٔ زمانی: <b>{tz}</b>\n"
                    "📏 تعداد خبر: <b>{size}</b>\n"
                    "🔔 ارسال خودکار: <b>{active}</b>\n"
                    "📅 آخر هفته: <b>{weekends}</b>",
        "on": "روشن",
        "btn_lang": "🌐 English",
        "btn_hour": "⏰ ساعت ارسال",
        "btn_tz": "🌍 منطقهٔ زمانی",
        "btn_size": "📏 تعداد خبر",
        "btn_active_on": "🔔 ارسال خودکار: روشن",
        "btn_active_off": "🔕 ارسال خودکار: خاموش",
        "btn_weekends_on": "📅 آخر هفته: روشن",
        "btn_weekends_off": "📅 آخر هفته: خاموش",
        "pick_hour": "<b>⏰ ساعت ارسال</b>\n\nخلاصه هر روز چه ساعتی برسه؟",
        "pick_tz": "<b>🌍 منطقهٔ زمانی</b>\n\nساعت ارسال بر اساس کدوم منطقه باشه؟",
        "pick_size": "<b>📏 تعداد خبر</b>\n\nهر خلاصه حداکثر چند خبر داشته باشه؟",
        "stories": "{n} خبر",
        "building": "⏳ <b>دارم خبرها رو جمع می‌کنم…</b>\n\n{bar}",
        "digest_head": "<b>📰 مارکت دایجست</b> · {date}\n"
                       "<i>{n} خبر از {s} منبع</i>",
        "page": "صفحهٔ {i} از {n}",
        "empty": "<b>☕️ فعلاً خبر تازه‌ای نیست.</b>\n\nچند ساعت دیگه دوباره سر بزن.",
        "failed_sources": "⚠️ در دسترس نبود: {names}",
        "ago_min": "{n} دقیقه پیش",
        "ago_hour": "{n} ساعت پیش",
        "ago_day": "{n} روز پیش",
        "saved": "ذخیره شد ✓",
        "help": "<b>❓ راهنما</b>\n\n"
                "📰 <b>خلاصهٔ امروز</b>: همین الان خبرهای ۲۴ ساعت گذشته\n"
                "📚 <b>منابع</b>: سایت‌ها رو روشن و خاموش کن یا RSS خودت رو اضافه کن\n"
                "🏷 <b>موضوع‌ها</b>: فقط چیزی که برات مهمه\n"
                "⚙️ <b>تنظیمات</b>: زبان، ساعت ارسال و تعداد خبر\n\n"
                "خبرهای تکراری از چند منبع یکی می‌شن و تبلیغات و تخفیف‌ها حذف می‌شن.\n\n"
                "کد این ربات متن‌بازه:\ngithub.com/Blackdevil7483/automated-market-intel-digest",
        "scheduled_head": "☀️ <b>خلاصهٔ امروزت آماده‌ست</b>",
    },
    "en": {
        "welcome": "<b>📰 Welcome to Market Digest, {name}!</b>\n\n"
                   "Every day I collect the tech and AI stories that matter from the sources you pick, "
                   "merge the duplicates and deliver them on your schedule.\n\n"
                   "Start from the menu below 👇",
        "menu": "<b>🏠 Main menu</b>\n\n"
                "📚 Sources: <b>{sources}</b>\n"
                "🏷 Topics: <b>{topics}</b>\n"
                "⏰ Delivery: <b>{schedule}</b>",
        "all": "all",
        "off": "off",
        "daily_at": "daily at {hour}",
        "weekdays_at": "weekdays at {hour}",
        "btn_digest": "📰 Today's digest",
        "btn_sources": "📚 Sources",
        "btn_topics": "🏷 Topics",
        "btn_settings": "⚙️ Settings",
        "btn_help": "❓ Help",
        "btn_back": "‹ Back",
        "btn_home": "🏠 Menu",
        "btn_refresh": "🔄 Refresh",
        "sources": "<b>📚 News sources</b>\n\nTap a source to switch it on or off. "
                   "You can also add any site's RSS feed.",
        "group_tech": "🌐 Tech",
        "group_ai": "🤖 AI",
        "group_community": "💬 Community",
        "group_fa": "🇮🇷 Persian",
        "group_custom": "⭐️ Your feeds",
        "btn_add_source": "➕ Add an RSS link",
        "ask_source": "<b>➕ Add a source</b>\n\nSend me the site's RSS or Atom link.\n"
                      "Example: <code>https://example.com/feed</code>",
        "btn_cancel": "✖️ Cancel",
        "checking": "⏳ Checking that link…",
        "source_added": "✅ <b>{name}</b> added ({count} stories found).",
        "source_bad": "⚠️ That doesn't look like a working feed ({reason}). Send another link or tap Cancel.",
        "source_dup": "That source is already on your list.",
        "source_limit": "You can have up to {n} feeds of your own.",
        "need_one": "Keep at least one source switched on.",
        "topics": "<b>🏷 Topics</b>\n\nI'll only send stories from the ticked topics. "
                  "Tick none to get everything.",
        "topic_ai": "AI",
        "topic_bigtech": "Big Tech",
        "topic_security": "Security",
        "topic_policy": "Policy & Legal",
        "topic_startups": "Startups & Funding",
        "topic_gadgets": "Gadgets",
        "topic_general": "Everything else",
        "settings": "<b>⚙️ Settings</b>\n\n"
                    "🌐 Language: <b>English</b>\n"
                    "⏰ Delivery time: <b>{hour}</b>\n"
                    "🌍 Time zone: <b>{tz}</b>\n"
                    "📏 Stories: <b>{size}</b>\n"
                    "🔔 Auto delivery: <b>{active}</b>\n"
                    "📅 Weekends: <b>{weekends}</b>",
        "on": "on",
        "btn_lang": "🌐 فارسی",
        "btn_hour": "⏰ Delivery time",
        "btn_tz": "🌍 Time zone",
        "btn_size": "📏 Stories",
        "btn_active_on": "🔔 Auto delivery: on",
        "btn_active_off": "🔕 Auto delivery: off",
        "btn_weekends_on": "📅 Weekends: on",
        "btn_weekends_off": "📅 Weekends: off",
        "pick_hour": "<b>⏰ Delivery time</b>\n\nWhen should the digest arrive each day?",
        "pick_tz": "<b>🌍 Time zone</b>\n\nWhich time zone is that in?",
        "pick_size": "<b>📏 Stories</b>\n\nHow many stories per digest, at most?",
        "stories": "{n} stories",
        "building": "⏳ <b>Collecting the news…</b>\n\n{bar}",
        "digest_head": "<b>📰 Market Digest</b> · {date}\n"
                       "<i>{n} stories from {s} sources</i>",
        "page": "page {i} of {n}",
        "empty": "<b>☕️ Nothing new right now.</b>\n\nCheck back in a few hours.",
        "failed_sources": "⚠️ Unavailable: {names}",
        "ago_min": "{n} min ago",
        "ago_hour": "{n}h ago",
        "ago_day": "{n}d ago",
        "saved": "Saved ✓",
        "help": "<b>❓ Help</b>\n\n"
                "📰 <b>Today's digest</b>: the last 24 hours, right now\n"
                "📚 <b>Sources</b>: switch sites on and off, or add your own RSS\n"
                "🏷 <b>Topics</b>: only what you care about\n"
                "⚙️ <b>Settings</b>: language, delivery time and length\n\n"
                "Stories covered by several sources are merged; ads and deal posts are dropped.\n\n"
                "This bot is open source:\ngithub.com/Blackdevil7483/automated-market-intel-digest",
        "scheduled_head": "☀️ <b>Your digest is ready</b>",
    },
}


def t(lang: str, key: str, **kw) -> str:
    text = STRINGS.get(lang, STRINGS["en"]).get(key) or STRINGS["en"][key]
    if kw:
        if lang == "fa":
            kw = {k: num(lang, v) if isinstance(v, int) else v for k, v in kw.items()}
        text = text.format(**kw)
    return text


def num(lang: str, value) -> str:
    s = str(value)
    return s.translate(FA_DIGITS) if lang == "fa" else s

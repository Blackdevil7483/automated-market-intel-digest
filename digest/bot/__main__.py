"""Run the bot: python -m digest.bot

Needs TELEGRAM_BOT_TOKEN (in the environment or .env). Uses long polling,
so it works from a laptop or any small server without a public URL."""
from __future__ import annotations

import logging
import os
import sys
import threading

from ..config import load_dotenv
from .app import Bot
from .prefs import PrefsStore
from .telegram import Telegram


def main() -> int:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", stream=sys.stderr)
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN is not set", file=sys.stderr)
        return 2

    bot = Bot(Telegram(token), PrefsStore(os.getenv("BOT_DB", "bot.db")))
    me = bot.api.call("getMe")
    logging.info("running as @%s, press Ctrl+C to stop", me["username"])

    stop = threading.Event()
    threading.Thread(target=bot.scheduler, args=(stop,), daemon=True).start()
    try:
        bot.poll(stop)
    except KeyboardInterrupt:
        stop.set()
    return 0


if __name__ == "__main__":
    sys.exit(main())

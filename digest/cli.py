from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone

from . import deliver
from .config import Config, Env
from .pipeline import run
from .render import render_markdown, render_plain
from .store import SeenStore
from .summarize import LLMSummarizer

log = logging.getLogger("digest")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="digest", description="Build a market-intel digest from RSS/Atom feeds.")
    p.add_argument("-c", "--config", default="feeds.toml")
    p.add_argument("-o", "--out-dir", default="digests")
    p.add_argument("--hours", type=int, help="override the time window from the config")
    p.add_argument("--offline", action="store_true", help="no LLM, extractive summaries only")
    p.add_argument("--no-send", action="store_true", help="write the file but skip Telegram/Slack/email")
    p.add_argument("--no-state", action="store_true", help="don't remember sent items (good for testing)")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)-7s %(message)s",
        stream=sys.stderr,
    )

    cfg = Config.load(args.config)
    if args.hours:
        cfg.window_hours = args.hours
    env = Env.load()

    llm = None
    if not args.offline and env.api_base and env.model:
        llm = LLMSummarizer(env.api_base, env.api_key, env.model)
    log.info("summaries: %s", f"LLM ({env.model})" if llm else "extractive (offline)")

    store = None if args.no_state else SeenStore(env.db_path)
    now = datetime.now(timezone.utc)
    items, report = run(cfg, store, llm, now=now)

    markdown = render_markdown(cfg.title, items, report, now)
    path = deliver.to_file(markdown, args.out_dir, f"{now:%Y-%m-%d}.md")
    log.info("wrote %s (%d stories, %d source errors)", path, len(items), len(report.errors))

    if not args.no_send and items:
        deliver.send_all(env, f"{cfg.title} — {now:%b %d}", markdown, render_plain(cfg.title, items))

    if store:
        store.mark(items)
        store.prune()
        store.close()

    # exit 1 only if every source failed, so cron/CI flags a real outage
    return 1 if report.errors and len(report.errors) == len(cfg.sources) else 0

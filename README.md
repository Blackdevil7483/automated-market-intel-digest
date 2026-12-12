# automated-market-intel-digest

![tests](https://github.com/Blackdevil7483/automated-market-intel-digest/actions/workflows/tests.yml/badge.svg)

**Problem:** keeping up with competitors and industry news means opening a dozen sites every morning, skimming the same story five times, and still missing things.
**Input:** a list of RSS/Atom feeds and a few keywords in one TOML file.
**Output:** one clean Markdown digest per day: new stories only, duplicates merged, grouped by topic, each with a short summary, sent to Telegram, Slack or email.

Runs on Python's standard library alone. The LLM is optional: without an API key it writes extractive summaries, so the whole thing works for free, including on GitHub Actions.

**Who it's for:** founders, product and marketing teams who want one short daily brief on their market instead of a dozen open tabs, without paying for a monitoring tool.

## See it run

A real offline run on today's feeds (the full file is in [`examples/sample-digest.md`](examples/sample-digest.md)):

![digest run](docs/p2-digest.png)

---

## Pipeline

```mermaid
flowchart LR
    A[feeds.toml] --> B[Fetch feeds<br/>in parallel]
    B -->|timeout / 4xx / bad XML| X[Logged in run report,<br/>other feeds continue]
    B --> C[Parse RSS + Atom]
    C --> D[Time window +<br/>include/exclude filters]
    D --> E[(seen.db<br/>skip already sent)]
    E --> F[Dedupe<br/>URL + similar headlines]
    F --> G[Optional full-text fetch]
    G --> H{LLM configured?}
    H -->|yes| I[LLM summary] --> J{Quality checks}
    J -->|fail| K[Extractive summary]
    H -->|no| K
    J -->|pass| L[Group by topic]
    K --> L
    L --> M[Markdown file + Telegram / Slack / email]
```

## What you get

A real run against Ars Technica, The Verge and Hacker News is in [`examples/sample-digest.md`](examples/sample-digest.md). An entry looks like this:

> **[Critical Windows vulnerability is under mass exploitation by a hacker free-for-all](https://arstechnica.com/security/2026/12/critical-windows-vulnerability-is-under-mass-exploitation-by-dozens-of-adversaries/)**
> <sub>Ars Technica · Dec 10, 21:02 UTC</sub>
>
> A critical Windows vulnerability is under mass exploitation by dozens of distinct adversaries who are attempting—successfully, in many cases—to breach organizations' cloud infrastructure, steal their credentials, and install cryptominers and other types of malware. Microsoft patched the vulnerability on Tuesday as part of its monthly update cycle.

Every digest ends with a collapsible run report: how many items were fetched, how many were new, duplicates removed, which summary engine was used, and which sources failed.

## Quick start

```bash
git clone https://github.com/Blackdevil7483/automated-market-intel-digest.git
cd automated-market-intel-digest
python -m digest --offline --no-send --no-state
# -> digests/YYYY-MM-DD.md
```

Python 3.11+, nothing to install. For LLM summaries and delivery:

```bash
cp .env.example .env     # add a free Groq/Gemini key, a Telegram bot token, etc.
python -m digest
```

| Flag | What it does |
|---|---|
| `-c feeds.toml` | config file to use |
| `--hours 48` | override the time window |
| `--offline` | skip the LLM even if a key is set |
| `--no-send` | only write the Markdown file |
| `--no-state` | don't remember sent stories (handy while testing) |

### Configuring sources

```toml
[digest]
title = "Tech & AI Market Digest"
window_hours = 24
max_items = 15
max_per_source = 5          # stop one busy feed from taking over

[[sources]]
name = "Hacker News"
url = "https://hnrss.org/frontpage?points=150"
fetch_full_text = true      # the feed only has links, so read the article itself

[filters]
include = []                # e.g. ["competitor-name", "our category"]
exclude = ["sponsored", "best deals"]

[topics]
"Security" = ["breach", "hack", "vulnerab", "ransomware"]
```

Topic keywords match at the start of a word, so `vulnerab` catches *vulnerability* and `ai` doesn't catch *again*.

## Error handling

Feeds break all the time. The rule is: a single bad source or a single bad article never stops the digest.

| Situation | What happens |
|---|---|
| Feed times out or returns 5xx / 429 | retried twice with backoff, then reported in the run report |
| Feed returns 403 / 404 | not retried, reported |
| Response isn't RSS/Atom (HTML error page, garbage) | `FeedParseError`, reported, other feeds continue |
| Item has no title or link | dropped silently |
| Item has no date | kept (some feeds never send dates) |
| Article page blocked or paywalled | falls back to the feed's own excerpt |
| Text too short to summarize | listed as a link without a summary |
| LLM down, rate-limited or returns bad JSON | extractive summary instead |
| LLM summary contains a number that isn't in the source | rejected, extractive summary instead |
| LLM says the page is a paywall/cookie wall | rejected, extractive summary instead |
| Telegram/Slack/email fails | logged; the other channels still send |
| Every source failed | exit code 1, so cron or CI shows a red run |

The number check is cheap and catches the most common kind of made-up detail in news summaries (wrong amounts, dates, counts).

## Deduplication

1. **Same link:** URLs are normalised first (`utm_*`, `fbclid`, `www.`, trailing slashes and fragments removed).
2. **Same story, different outlet:** headlines are compared by shared keywords. *"Acme raises $40 million Series B to expand its AI support platform"* and *"Acme lands $40M Series B for its AI customer support platform"* are merged into one entry with "also covered by …".
3. **Already sent:** URLs from earlier runs (and their merged duplicates) are stored in SQLite for 90 days.

## Interactive Telegram bot

Besides the one-shot digest, there is a menu-driven bot where every user sets up their own digest with buttons, no commands to remember:

- **Sources:** switch 15 built-in feeds on and off (tech, AI labs, Hacker News, two Persian outlets) or add any RSS/Atom link; the link is checked before it's saved
- **Topics:** AI, Big Tech, Security, Policy, Startups, Gadgets, or everything
- **Settings:** Persian or English interface, delivery hour, time zone, stories per digest, weekends on/off
- **Digest view:** stories grouped by topic, paged with ◀️ ▶️ and topic shortcuts, edited in place so the chat stays clean

```bash
echo "TELEGRAM_BOT_TOKEN=123:abc" > .env
python -m digest.bot
```

It uses long polling, so it runs from a laptop or any small server without a public URL. Settings live in `bot.db` (SQLite). Bot name, photo and description are set once in BotFather or with `setMyDescription` / `setMyProfilePhoto`; the images are in `assets/`. No model is involved: summaries are extractive, and news stays in the language of its source.

## Running it every morning for free

`.github/workflows/digest.yml` runs the digest on GitHub Actions. Add your keys as repository secrets, uncomment the `schedule` block, and the "already sent" database is kept between runs with the Actions cache. Each digest is also uploaded as a build artifact.

## Project layout

```
digest/
  cli.py         command line entry point
  pipeline.py    fetch -> filter -> dedupe -> summarize
  feeds.py       RSS 2.0 and Atom parsing
  fetch.py       HTTP with retries and size limits
  dedupe.py      URL + headline deduplication
  summarize.py   LLM + extractive summaries, quality checks
  render.py      Markdown and short text output
  deliver.py     file, Telegram, Slack, email
  store.py       SQLite "already sent" list
  prompts/summarize.txt
  bot/           interactive Telegram bot (menus, per-user prefs, scheduler)
assets/          bot banner and avatar
feeds.toml       example config
examples/        a real digest produced by the offline mode
tests/           31 tests against local fixture feeds and a fake Telegram API, no network needed
```

## Tests

```bash
pip install pytest
python -m pytest -q
```

## Limitations & next steps

- **Feeds only.** Sources without RSS/Atom (most competitor pricing pages, LinkedIn) aren't covered. Some sites also block non-browser clients; TechCrunch, for example, answers 403, and it shows up as a failed source in the run report.
- **Offline summaries are extractive.** Without a model, the summary is the two most relevant sentences from the article, which is accurate but sometimes reads choppy.
- **Topic grouping is keyword-based.** It works for clear categories; overlapping topics land in whichever has the most keyword hits.
- **Headline dedupe can miss heavy rewrites.** Two outlets covering the same story with completely different wording will both appear.
- **The number check catches wrong figures, not wrong wording.** A model can still paraphrase badly without adding new numbers.

Next: per-competitor watchlists (page-change detection for sites without feeds), a weekly roll-up mode, and an HTML email template.

## About the data

`examples/sample-digest.md` is real output from public RSS feeds (December 2026), generated in offline mode, so its summaries are extractive rather than LLM-written. The feeds in `tests/fixtures/` are synthetic: the companies and stories in them are made up.

## License

MIT

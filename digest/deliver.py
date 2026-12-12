"""Delivery targets. Each one is optional and only runs when its env vars are set.
A failed delivery is logged and the others still go out."""
from __future__ import annotations

import json
import logging
import smtplib
import urllib.request
from email.message import EmailMessage
from pathlib import Path

from .config import Env

log = logging.getLogger(__name__)


def _post_json(url: str, payload: dict) -> None:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()


def to_file(markdown: str, out_dir: str, name: str) -> Path:
    path = Path(out_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    return path


def to_telegram(env: Env, text: str) -> None:
    _post_json(
        f"https://api.telegram.org/bot{env.telegram_token}/sendMessage",
        {"chat_id": env.telegram_chat_id, "text": text, "disable_web_page_preview": True},
    )


def to_slack(env: Env, text: str) -> None:
    _post_json(env.slack_webhook, {"text": text})


def to_email(env: Env, subject: str, markdown: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = env.smtp_user
    msg["To"] = env.email_to
    msg.set_content(markdown)
    with smtplib.SMTP(env.smtp_host, env.smtp_port, timeout=30) as smtp:
        smtp.starttls()
        smtp.login(env.smtp_user, env.smtp_password)
        smtp.send_message(msg)


def send_all(env: Env, subject: str, markdown: str, plain: str) -> list[str]:
    targets = []
    if env.telegram_token and env.telegram_chat_id:
        targets.append(("telegram", lambda: to_telegram(env, plain)))
    if env.slack_webhook:
        targets.append(("slack", lambda: to_slack(env, plain)))
    if env.smtp_host and env.email_to:
        targets.append(("email", lambda: to_email(env, subject, markdown)))

    delivered = []
    for name, send in targets:
        try:
            send()
            delivered.append(name)
            log.info("sent to %s", name)
        except Exception as exc:  # one broken channel shouldn't block the rest
            log.error("delivery to %s failed: %s", name, exc)
    return delivered

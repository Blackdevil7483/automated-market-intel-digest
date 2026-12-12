"""A very small Telegram Bot API client. Only the calls the bot actually uses."""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
import uuid

log = logging.getLogger(__name__)


class TelegramError(Exception):
    def __init__(self, method: str, description: str, code: int = 0):
        super().__init__(f"{method}: {description}")
        self.description = description
        self.code = code


class Telegram:
    def __init__(self, token: str, base: str = "https://api.telegram.org"):
        self.url = f"{base}/bot{token}/"

    def call(self, method: str, http_timeout: float = 30, **params):
        payload = {k: v for k, v in params.items() if v is not None}
        req = urllib.request.Request(
            self.url + method,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        return self._send(method, req, http_timeout)

    def upload(self, method: str, field: str, path: str, **params):
        """multipart/form-data, for sending a local photo."""
        boundary = uuid.uuid4().hex
        parts = []
        for key, value in params.items():
            if value is None:
                continue
            if not isinstance(value, str):
                value = json.dumps(value)
            parts.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
            )
        with open(path, "rb") as fh:
            data = fh.read()
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{path.rsplit("/", 1)[-1]}"\r\n'
            f"Content-Type: image/jpeg\r\n\r\n".encode() + data + b"\r\n"
        )
        parts.append(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(
            self.url + method,
            data=b"".join(parts),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        return self._send(method, req, 60)

    def _send(self, method: str, req: urllib.request.Request, timeout: float):
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                body = json.loads(exc.read() or b"{}")
                if exc.code == 429:  # flood control, Telegram tells us how long to wait
                    time.sleep(body.get("parameters", {}).get("retry_after", 2))
                    continue
                if exc.code >= 500 and attempt < 2:
                    time.sleep(2)
                    continue
                raise TelegramError(method, body.get("description", str(exc)), exc.code) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                if attempt == 2:
                    raise TelegramError(method, str(exc)) from None
                time.sleep(2)
                continue
            if not body.get("ok"):
                raise TelegramError(method, body.get("description", "unknown error"))
            return body["result"]
        raise TelegramError(method, "gave up after retries")

from __future__ import annotations

import logging
import time
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (compatible; market-intel-digest/0.1; +https://github.com/Blackdevil7483/automated-market-intel-digest)"
MAX_BYTES = 3_000_000


class FetchError(Exception):
    pass


def fetch(url: str, timeout: float = 15, retries: int = 2) -> str:
    """GET a URL and return decoded text. Retries network errors and 5xx/429;
    4xx (404, 403 paywalls, ...) fail straight away."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    last = ""
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise FetchError(f"response larger than {MAX_BYTES // 1_000_000} MB")
                charset = resp.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, errors="replace")
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
            if exc.code != 429 and exc.code < 500:
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = getattr(exc, "reason", None) and str(exc.reason) or str(exc)
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))
            log.debug("retrying %s (%s)", url, last)
    raise FetchError(last or "unknown error")

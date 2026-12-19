from __future__ import annotations

import time
from collections import defaultdict

import httpx

from app.config.settings import settings


class RateLimiter:
    def __init__(self, min_interval: float = 1.0) -> None:
        self.min_interval = min_interval
        self._last: dict[str, float] = defaultdict(float)

    def wait(self, host: str) -> None:
        now = time.monotonic()
        elapsed = now - self._last[host]
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last[host] = time.monotonic()


limiter = RateLimiter(min_interval=settings.source_delay_seconds)


def http_get(url: str, retries: int = 2) -> httpx.Response:
    host = httpx.URL(url).host or "unknown"
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        limiter.wait(host)
        try:
            with httpx.Client(
                timeout=settings.request_timeout_seconds,
                follow_redirects=True,
                headers={"User-Agent": settings.user_agent, "Accept": "*/*"},
            ) as client:
                response = client.get(url)
                if response.status_code >= 500 and attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                return response
        except httpx.HTTPError as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    if last_error:
        raise last_error
    raise RuntimeError(f"Failed to GET {url}")

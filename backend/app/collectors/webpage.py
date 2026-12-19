from __future__ import annotations

from bs4 import BeautifulSoup

from app.collectors.http import http_get
from app.collectors.types import CollectedItem, CollectionResult
from app.config.settings import settings


def collect_webpage(source: dict) -> CollectionResult:
    """Conservative public HTML listing collector. Does not log in or bypass paywalls."""
    list_url = source.get("list_url") or source.get("homepage_url")
    if not list_url:
        return CollectionResult(
            source_slug=source["slug"], status="failed", error="No list_url or homepage_url"
        )
    try:
        response = http_get(list_url)
        if response.status_code >= 400:
            return CollectionResult(
                source_slug=source["slug"],
                status="failed",
                error=f"HTTP {response.status_code} for {list_url}",
            )
        soup = BeautifulSoup(response.text, "lxml")
        selector = (source.get("extra") or {}).get("item_selector", "article a[href], h2 a[href]")
        items: list[CollectedItem] = []
        seen: set[str] = set()
        for anchor in soup.select(selector):
            href = anchor.get("href")
            title = anchor.get_text(" ", strip=True)
            if not href or not title or len(title) < 12:
                continue
            if href.startswith("/"):
                from urllib.parse import urljoin

                href = urljoin(list_url, href)
            if href in seen:
                continue
            seen.add(href)
            items.append(
                CollectedItem(
                    headline=title[:500],
                    url=href,
                    source_name=source["name"],
                    source_type="webpage",
                    excerpt=None,
                    language=source.get("language") or "en",
                    category=source.get("category"),
                    country=source.get("country"),
                )
            )
            if len(items) >= settings.max_items_per_source:
                break
        if not items:
            return CollectionResult(
                source_slug=source["slug"],
                status="failed",
                error="No article links extracted from public page",
            )
        return CollectionResult(
            source_slug=source["slug"], status="ok", items=items, items_found=len(items)
        )
    except Exception as exc:  # noqa: BLE001
        return CollectionResult(source_slug=source["slug"], status="failed", error=str(exc))

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import mktime

import feedparser

from app.collectors.http import http_get
from app.collectors.types import CollectedItem, CollectionResult
from app.config.settings import settings


def _parse_date(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        parsed = entry.get(key)
        if parsed:
            try:
                return datetime.fromtimestamp(mktime(parsed), tz=timezone.utc)
            except (OverflowError, ValueError, TypeError, OSError):
                pass
    for key in ("published", "updated"):
        raw = entry.get(key)
        if not raw:
            continue
        try:
            dt = parsedate_to_datetime(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            continue
    return None


def collect_rss(source: dict) -> CollectionResult:
    feed_url = source.get("feed_url")
    if not feed_url:
        return CollectionResult(
            source_slug=source["slug"],
            status="failed",
            error="No feed_url configured",
        )
    try:
        response = http_get(feed_url)
        if response.status_code >= 400:
            return CollectionResult(
                source_slug=source["slug"],
                status="failed",
                error=f"HTTP {response.status_code} for {feed_url}",
            )
        parsed = feedparser.parse(response.content)
        if parsed.bozo and not parsed.entries:
            return CollectionResult(
                source_slug=source["slug"],
                status="failed",
                error=str(getattr(parsed, "bozo_exception", "unreadable feed")),
            )
        items: list[CollectedItem] = []
        for entry in parsed.entries[: settings.max_items_per_source]:
            url = entry.get("link") or entry.get("id")
            title = (entry.get("title") or "").strip()
            if not url or not title:
                continue
            excerpt = None
            if entry.get("summary"):
                excerpt = str(entry.summary)
            elif entry.get("description"):
                excerpt = str(entry.description)
            content = None
            if entry.get("content"):
                try:
                    content = entry.content[0].value
                except (IndexError, AttributeError, TypeError):
                    content = None
            if (source.get("extra") or {}).get("headline_only"):
                excerpt = None
                content = None
            author = None
            if entry.get("author"):
                author = entry.author
            published_at = _parse_date(entry)
            max_age_hours = (source.get("extra") or {}).get("max_article_age_hours")
            if (
                published_at
                and max_age_hours
                and (datetime.now(timezone.utc) - published_at).total_seconds() > int(max_age_hours) * 3600
            ):
                continue
            items.append(
                CollectedItem(
                    headline=title,
                    url=str(url),
                    source_name=source["name"],
                    source_type=source.get("source_type") or "rss",
                    published_at=published_at,
                    excerpt=_strip_html(excerpt) if excerpt else None,
                    raw_text=_strip_html(content) if content else None,
                    author=author,
                    language=source.get("language") or "en",
                    category=source.get("category"),
                    country=source.get("country"),
                )
            )
        return CollectionResult(
            source_slug=source["slug"],
            status="ok",
            items=items,
            items_found=len(items),
        )
    except Exception as exc:  # noqa: BLE001 — collector boundary
        return CollectionResult(source_slug=source["slug"], status="failed", error=str(exc))


def _strip_html(value: str | None) -> str | None:
    if not value:
        return value
    try:
        from bs4 import BeautifulSoup

        text = BeautifulSoup(value, "lxml").get_text(" ", strip=True)
        return text[:8000]
    except Exception:
        return value[:8000]

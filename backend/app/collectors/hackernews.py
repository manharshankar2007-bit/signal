from __future__ import annotations

from datetime import datetime, timezone

from app.collectors.http import http_get
from app.collectors.types import CollectedItem, CollectionResult
from app.config.settings import settings

API = "https://hacker-news.firebaseio.com/v0"


def collect_hackernews(source: dict) -> CollectionResult:
    try:
        listing = http_get(f"{API}/topstories.json")
        listing.raise_for_status()
        ids = listing.json()[: min(30, settings.max_items_per_source)]
        items: list[CollectedItem] = []
        for story_id in ids:
            response = http_get(f"{API}/item/{story_id}.json")
            if response.status_code >= 400:
                continue
            data = response.json() or {}
            title = data.get("title")
            if not title:
                continue
            url = data.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
            published = None
            if data.get("time"):
                published = datetime.fromtimestamp(int(data["time"]), tz=timezone.utc)
            items.append(
                CollectedItem(
                    headline=title,
                    url=url,
                    source_name=source["name"],
                    source_type="hackernews",
                    published_at=published,
                    excerpt=data.get("text"),
                    author=data.get("by"),
                    category=source.get("category") or "research",
                    country=source.get("country"),
                    content_type="discussion",
                    extra={"hn_id": story_id, "score": data.get("score"), "descendants": data.get("descendants")},
                )
            )
        return CollectionResult(
            source_slug=source["slug"], status="ok", items=items, items_found=len(items)
        )
    except Exception as exc:  # noqa: BLE001
        return CollectionResult(source_slug=source["slug"], status="failed", error=str(exc))

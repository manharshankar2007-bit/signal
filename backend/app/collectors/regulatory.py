from app.collectors.rss import collect_rss
from app.collectors.types import CollectionResult
from app.collectors.webpage import collect_webpage


def collect_regulatory(source: dict) -> CollectionResult:
    if source.get("feed_url"):
        result = collect_rss(source)
        if result.status == "ok" and result.items:
            for item in result.items:
                item.source_type = "regulatory"
                item.content_type = "official"
                item.category = source.get("category") or "india"
            return result
        if not source.get("list_url"):
            return result
    return collect_webpage(source)

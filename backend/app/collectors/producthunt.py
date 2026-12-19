from app.collectors.rss import collect_rss
from app.collectors.types import CollectionResult


def collect_producthunt(source: dict) -> CollectionResult:
    payload = dict(source)
    payload["source_type"] = "producthunt"
    result = collect_rss(payload)
    for item in result.items:
        item.source_type = "producthunt"
        item.content_type = "product"
        item.category = source.get("category") or "entrepreneurship"
    return result

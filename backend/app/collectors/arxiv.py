from app.collectors.rss import collect_rss
from app.collectors.types import CollectionResult


def collect_arxiv(source: dict) -> CollectionResult:
    payload = dict(source)
    payload["source_type"] = "arxiv"
    result = collect_rss(payload)
    for item in result.items:
        item.source_type = "arxiv"
        item.content_type = "paper"
        item.category = source.get("category") or "research"
    return result

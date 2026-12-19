from __future__ import annotations

from datetime import datetime, timezone

from app.config.settings import settings
from app.models import Article

KEYWORD_BOOSTS = [
    (["fed", "interest rate", "inflation", "gdp", "recession"], 12),
    (["ipo", "acquisition", "merger", "funding", "series"], 10),
    (["ai model", "llm", "openai", "anthropic", "nvidia"], 10),
    (["rbi", "sebi", "reserve bank", "budget"], 12),
    (["war", "sanctions", "election", "treaty"], 10),
]


def _weights() -> tuple[float, float, float, float]:
    values = (
        max(0.0, settings.importance_event_weight),
        max(0.0, settings.importance_relevance_weight),
        max(0.0, settings.importance_credibility_weight),
        max(0.0, settings.importance_corroboration_weight),
    )
    total = sum(values)
    return tuple(value / total for value in values) if total else (0.35, 0.25, 0.20, 0.20)


def final_importance_score(
    event: float,
    relevance: float,
    credibility: float,
    corroboration: float,
    recency: float,
) -> int:
    event_weight, relevance_weight, credibility_weight, corroboration_weight = _weights()
    weighted = (
        event_weight * event
        + relevance_weight * relevance
        + credibility_weight * credibility
        + corroboration_weight * corroboration
    )
    max_adjustment = max(0.0, settings.recency_adjustment_max)
    adjustment = ((recency - 50.0) / 50.0) * max_adjustment
    return int(max(0, min(100, round(weighted + adjustment))))


def heuristic_scores(article: Article, corroboration: int = 0) -> dict:
    credibility = float(article.source_credibility or 70)
    now = datetime.now(timezone.utc)
    recency = 40.0
    if article.published_at:
        published = article.published_at
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        hours = max(0.0, (now - published.astimezone(timezone.utc)).total_seconds() / 3600)
        recency = max(0.0, 100.0 - hours * 1.2)
    text = f"{article.headline} {article.excerpt or ''}".lower()
    event = 45.0
    for words, boost in KEYWORD_BOOSTS:
        if any(word in text for word in words):
            event += boost
    event = min(95.0, event)
    if article.content_type in {"official", "paper"}:
        event = min(100.0, event + 6)
    relevance = 55.0
    if article.primary_category in {"finance", "technology", "india", "entrepreneurship"}:
        relevance += 10
    corroboration_score = min(100.0, 20.0 + max(0, corroboration) * 25)
    total = final_importance_score(event, relevance, credibility, corroboration_score, recency)
    event_weight, relevance_weight, credibility_weight, corroboration_weight = _weights()
    explanation = (
        f"Weighted core (event {event:.0f}×{event_weight:.0%}, relevance {relevance:.0f}×{relevance_weight:.0%}, "
        f"source credibility {credibility:.0f}×{credibility_weight:.0%}, "
        f"corroboration {corroboration_score:.0f}×{corroboration_weight:.0%}); "
        f"recency {recency:.0f} adjusts the result by up to ±{settings.recency_adjustment_max:.1f} points. "
        f"Corroborating reports={max(0, corroboration)}. Social engagement is not used."
    )
    return {
        "event_importance": event,
        "source_credibility": credibility,
        "relevance_score": relevance,
        "corroboration_score": corroboration_score,
        "recency_score": recency,
        "importance_score": total,
        "scoring_explanation": explanation,
    }

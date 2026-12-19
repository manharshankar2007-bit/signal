from __future__ import annotations

import math
from datetime import datetime, timezone

WEIGHTS = {
    "real_world_significance": 0.25,
    "economic_business_impact": 0.20,
    "long_term_consequences": 0.20,
    "editorial_relevance": 0.15,
    "source_credibility_and_corroboration": 0.15,
    "novelty_and_timeliness": 0.05,
}


def recency_signal(published_at: datetime | None, now: datetime | None = None) -> float:
    if not published_at:
        return 35.0
    now = now or datetime.now(timezone.utc)
    published = published_at.replace(tzinfo=timezone.utc) if published_at.tzinfo is None else published_at.astimezone(timezone.utc)
    age_hours = max(0.0, (now - published).total_seconds() / 3600)
    return max(0.0, min(100.0, 100.0 * math.exp(-age_hours / 36.0)))


def score_components(
    *,
    significance: float,
    economic_impact: float,
    long_term_consequences: float,
    relevance: float,
    novelty: float,
    source_credibility: float,
    independent_publishers: int,
    published_at: datetime | None,
    now: datetime | None = None,
) -> dict:
    clamp = lambda value: max(0.0, min(100.0, float(value)))
    timeliness = recency_signal(published_at, now)
    corroboration = min(100.0, 30.0 + max(0, independent_publishers - 1) * 25.0)
    source_corroboration = 0.70 * clamp(source_credibility) + 0.30 * corroboration
    novelty_timeliness = 0.70 * clamp(novelty) + 0.30 * timeliness
    components = {
        "real_world_significance": clamp(significance),
        "economic_business_impact": clamp(economic_impact),
        "long_term_consequences": clamp(long_term_consequences),
        "editorial_relevance": clamp(relevance),
        "source_credibility_and_corroboration": clamp(source_corroboration),
        "novelty_and_timeliness": clamp(novelty_timeliness),
    }
    contributions = {key: round(value * WEIGHTS[key], 2) for key, value in components.items()}
    return {
        "components": components,
        "weights": WEIGHTS.copy(),
        "contributions": contributions,
        "source_credibility": clamp(source_credibility),
        "independent_publishers": max(1, int(independent_publishers)),
        "corroboration_signal": corroboration,
        "novelty": clamp(novelty),
        "timeliness": round(timeliness, 1),
        "score": max(0, min(100, round(sum(contributions.values())))),
    }

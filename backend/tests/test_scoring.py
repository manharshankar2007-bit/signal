from datetime import datetime, timezone

from app.ai.scoring import final_importance_score, heuristic_scores
from app.models import Article


def test_heuristic_importance_in_range():
    article = Article(
        canonical_url="https://example.com/x",
        url="https://example.com/x",
        headline="RBI holds interest rates as inflation cools",
        source_name="RBI",
        source_type="regulatory",
        collected_at=datetime.now(timezone.utc),
        published_at=datetime.now(timezone.utc),
        excerpt="The Reserve Bank of India kept rates unchanged.",
        content_fingerprint="abc",
        source_credibility=95,
        primary_category="india",
        content_type="official",
    )
    scores = heuristic_scores(article, corroboration=1)
    assert 0 <= scores["importance_score"] <= 100
    assert "engagement" not in scores["scoring_explanation"].lower() or "not used" in scores[
        "scoring_explanation"
    ].lower()


def test_importance_weights_and_recency_adjustment():
    # Core weights are 35/25/20/20; neutral recency adds no adjustment.
    assert final_importance_score(100, 80, 60, 40, 50) == 75
    # The default recency adjustment is bounded by ±7.5 points.
    assert final_importance_score(100, 100, 100, 100, 100) == 100
    assert final_importance_score(0, 0, 0, 0, 0) == 0

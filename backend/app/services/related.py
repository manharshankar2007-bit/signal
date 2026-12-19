from __future__ import annotations

import re
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models import Article, RelatedStory

STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "with",
    "after",
    "from",
    "over",
    "new",
    "says",
    "said",
}


def _tokens(headline: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", headline.lower())
    return {w for w in words if w not in STOP and len(w) > 3}


def group_related_stories(db: Session) -> int:
    articles = (
        db.query(Article)
        .order_by(Article.published_at.desc().nullslast(), Article.collected_at.desc())
        .limit(250)
        .all()
    )
    buckets: list[list[Article]] = []
    for article in articles:
        tokens = _tokens(article.headline)
        placed = False
        for bucket in buckets:
            other = _tokens(bucket[0].headline)
            if not tokens or not other:
                continue
            score = len(tokens & other) / max(1, len(tokens | other))
            if score >= 0.42:
                bucket.append(article)
                placed = True
                break
        if not placed:
            buckets.append([article])
    created = 0
    for bucket in buckets:
        if len(bucket) < 2:
            continue
        lead = max(bucket, key=lambda a: a.importance_score or 0)
        key = re.sub(r"[^a-z0-9]+", "-", lead.headline.lower())[:80]
        story = db.query(RelatedStory).filter(RelatedStory.event_key == key).first()
        if not story:
            story = RelatedStory(
                title=lead.headline,
                event_key=key,
                summary=lead.excerpt,
                importance_score=lead.importance_score,
            )
            db.add(story)
            db.flush()
            created += 1
        for article in bucket:
            article.related_story_id = story.id
    return created

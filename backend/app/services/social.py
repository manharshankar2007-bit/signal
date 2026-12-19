from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.collectors.urls import extract_social_url
from app.models import Article, InfluentialPerson, SocialPost


def match_social_intelligence(db: Session) -> int:
    people = db.query(InfluentialPerson).filter(InfluentialPerson.enabled.is_(True)).all()
    if not people:
        return 0
    created = 0
    articles = (
        db.query(Article)
        .filter(Article.processing_status.in_(["collected", "analysed", "heuristic"]))
        .order_by(Article.collected_at.desc())
        .limit(200)
        .all()
    )
    existing = {
        (row.article_id, row.person_name)
        for row in db.query(SocialPost.article_id, SocialPost.person_name).all()
    }
    for article in articles:
        blob = f"{article.headline} {article.excerpt or ''} {article.raw_text or ''}"
        url, platform = extract_social_url(blob)
        for person in people:
            names = [person.name, *(person.aliases or [])]
            if not any(_contains_name(blob, name) for name in names if name and len(name) > 2):
                continue
            key = (article.id, person.name)
            if key in existing:
                continue
            is_original = bool(url and platform in {"x", "linkedin"})
            note = (
                "Original post URL cited in the reporting text."
                if is_original
                else "Editorial reporting that mentions this person. Not labelled as a direct social post."
            )
            db.add(
                SocialPost(
                    article_id=article.id,
                    person_name=person.name,
                    original_post_url=url if is_original else None,
                    platform=platform if is_original else "reported",
                    reporting_publication=article.source_name,
                    reporting_date=article.published_at or article.collected_at,
                    topic=article.primary_category,
                    summary=article.summary.concise_summary if article.summary else article.excerpt,
                    context=article.headline,
                    statement_source=article.source_name,
                    is_direct_quote=False,
                    is_original_social_post=is_original,
                    attribution_note=note,
                )
            )
            existing.add(key)
            created += 1
    return created


def _contains_name(text: str, name: str) -> bool:
    if name.startswith("@"):
        return name.lower() in text.lower()
    if len(name) <= 3:
        return False
    return re.search(rf"\b{re.escape(name)}\b", text, re.I) is not None

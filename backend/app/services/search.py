from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import String, cast, or_
from sqlalchemy.orm import Session

from app.models import Article, Entity, Source
from app.config.settings import settings
from app.services.editorial import ist_day_bounds


def search_articles(
    db: Session,
    q: str | None = None,
    category: str | None = None,
    source: str | None = None,
    min_importance: int | None = None,
    country: str | None = None,
    content_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort: str = "latest",
    limit: int = 50,
    offset: int = 0,
):
    # The publication surface follows the current IST issue and strict threshold.
    # A bookmark is an explicit user exception and survives the date rollover.
    start, end = ist_day_bounds()
    query = (
        db.query(Article)
        .join(Source, Article.source_id == Source.id)
        .filter(Source.enabled.is_(True))
        .filter(Article.importance_score > settings.min_publication_score)
        .filter(
            or_(
                ((Article.published_at >= start) & (Article.published_at < end)),
                ((Article.published_at.is_(None)) & (Article.collected_at >= start) & (Article.collected_at < end)),
            )
        )
    )
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Article.headline.ilike(like),
                Article.excerpt.ilike(like),
                Article.source_name.ilike(like),
                Article.author.ilike(like),
            )
        )
    if category:
        query = query.filter(
            or_(
                Article.primary_category == category,
                cast(Article.tags, String).ilike(f"%{category}%"),
            )
        )
    if source:
        query = query.filter(or_(Article.source_name == source, Article.source_id == source))
    if min_importance is not None:
        query = query.filter(Article.importance_score >= min_importance)
    if country:
        query = query.filter(Article.country == country)
    if content_type:
        query = query.filter(Article.content_type == content_type)
    if date_from:
        query = query.filter(Article.published_at >= date_from)
    if date_to:
        query = query.filter(Article.published_at <= date_to)
    if sort == "important":
        query = query.order_by(Article.importance_score.desc().nullslast(), Article.published_at.desc())
    elif sort == "relevant":
        query = query.order_by(Article.relevance_score.desc().nullslast(), Article.published_at.desc())
    else:
        query = query.order_by(Article.published_at.desc().nullslast(), Article.collected_at.desc())
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    return rows, total


def search_entities(db: Session, q: str, limit: int = 20):
    like = f"%{q.lower()}%"
    return (
        db.query(Entity)
        .filter(or_(Entity.normalized_name.ilike(like), Entity.name.ilike(f"%{q}%")))
        .limit(limit)
        .all()
    )


def search_sources(db: Session, q: str, limit: int = 20):
    like = f"%{q}%"
    return db.query(Source).filter(or_(Source.name.ilike(like), Source.slug.ilike(like))).limit(limit).all()

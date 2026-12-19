from __future__ import annotations

import logging
from collections import defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.models import (
    Article,
    ArticleEntity,
    Bookmark,
    DailyBriefing,
    Entity,
    RelatedStory,
    RelatedStoryArticle,
    SocialPost,
    Source,
    Summary,
)
from app.services.editorial import article_local_date, score_article

logger = logging.getLogger("signal.daily")


def make_daily_issue(db: Session, day: date | None = None, *, article_ids: list[str] | None = None) -> DailyBriefing:
    day = day or datetime.now(ZoneInfo(settings.scheduler_timezone)).date()
    key = day.isoformat()
    query = (
        db.query(Article)
        .join(Source, Article.source_id == Source.id)
        .filter(Source.enabled.is_(True))
        .filter((Article.importance_score > settings.min_publication_score) | Article.bookmarked.is_(True))
    )
    rows = query.order_by(Article.importance_score.desc().nullslast(), Article.published_at.desc().nullslast()).all()
    if article_ids is not None:
        requested = set(article_ids)
        rows = [article for article in db.query(Article).filter(Article.id.in_(requested)).all()]
    else:
        rows = [article for article in rows if article_local_date(article) == day]

    grouped: dict[str, list[Article]] = defaultdict(list)
    for article in rows:
        grouped[article.primary_category or "general"].append(article)
    sections = []
    for category, articles in sorted(grouped.items(), key=lambda item: (-max((a.importance_score or 0) for a in item[1]), item[0])):
        bullets = [f"{article.headline} — {article.source_name}" for article in articles[:8]]
        sections.append({"category": category, "bullets": bullets, "article_ids": [article.id for article in articles[:8]]})
    ids = [article.id for articles in grouped.values() for article in articles[:8]]
    intro = (
        f"{len(ids)} current developments cleared the strict score threshold (> {settings.min_publication_score}/100). "
        "This edition uses fixed local rules and RSS source text; no AI was used."
        if ids else
        f"No current development cleared the strict score threshold (> {settings.min_publication_score}/100) today. "
        "SIGNAL refreshes this issue after its next collection run; no AI is used."
    )
    row = db.query(DailyBriefing).filter(DailyBriefing.briefing_date == key).first()
    if row is None:
        row = DailyBriefing(briefing_date=key, title=f"SIGNAL Daily Intelligence — {key}")
        db.add(row)
    row.title = f"SIGNAL Daily Intelligence — {key}"
    row.intro = intro
    row.sections = sections
    row.article_ids = ids
    row.model_name = "deterministic-rules-v1"
    db.commit()
    db.refresh(row)
    return row


def daily_reset(db: Session, day: date | None = None, *, keep_issue_dates: set[str] | None = None) -> dict:
    day = day or datetime.now(ZoneInfo(settings.scheduler_timezone)).date()
    keep_issue_dates = set(keep_issue_dates or set())
    active = {source.id: source for source in db.query(Source).filter(Source.enabled.is_(True)).all()}
    articles = db.query(Article).all()
    keep_ids: set[str] = set()
    rescored = 0
    for article in articles:
        source = active.get(article.source_id)
        local_day = article_local_date(article)
        if source and local_day == day:
            scored = score_article(article)
            article.primary_category = scored["category"]
            article.subcategories = scored["subcategories"]
            article.event_importance = scored["components"]["real_world_significance"]
            article.relevance_score = scored["components"]["editorial_relevance"]
            article.source_credibility = float(source.credibility or 70)
            article.corroboration_score = scored["corroboration_signal"]
            article.recency_score = scored["timeliness"]
            article.importance_score = scored["score"]
            article.scoring_explanation = (
                "Deterministic local score; no AI. "
                + "; ".join(
                    f"{name} {scored['components'][name]:.0f}×{scored['weights'][name]:.0%}={scored['contributions'][name]:.2f}"
                    for name in scored["components"]
                )
            )[:2500]
            rescored += 1
            if article.importance_score > settings.min_publication_score:
                keep_ids.add(article.id)
    db.flush()

    delete_ids = [article.id for article in articles if article.id not in keep_ids]
    if delete_ids:
        db.query(ArticleEntity).filter(ArticleEntity.article_id.in_(delete_ids)).delete(synchronize_session=False)
        db.query(RelatedStoryArticle).filter(RelatedStoryArticle.article_id.in_(delete_ids)).delete(synchronize_session=False)
        db.query(SocialPost).filter(SocialPost.article_id.in_(delete_ids)).delete(synchronize_session=False)
        db.query(Summary).filter(Summary.article_id.in_(delete_ids)).delete(synchronize_session=False)
        db.query(Bookmark).filter(Bookmark.article_id.in_(delete_ids)).delete(synchronize_session=False)
        db.query(Article).filter(Article.id.in_(delete_ids)).update({Article.related_story_id: None}, synchronize_session=False)
        db.query(Article).filter(Article.id.in_(delete_ids)).delete(synchronize_session=False)
        db.query(RelatedStory).filter(~exists(select(Article.id).where(Article.related_story_id == RelatedStory.id))).delete(synchronize_session=False)
        db.query(Entity).filter(~exists(select(ArticleEntity.id).where(ArticleEntity.entity_id == Entity.id))).delete(synchronize_session=False)
    db.query(DailyBriefing).filter(DailyBriefing.briefing_date != day.isoformat(), DailyBriefing.briefing_date.notin_(keep_issue_dates)).delete(synchronize_session=False)
    db.commit()
    issue = make_daily_issue(db, day)
    remaining = db.query(func.count(Article.id)).scalar() or 0
    result = {
        "date": day.isoformat(),
        "rescored": rescored,
        "deleted": len(delete_ids),
        "retained": remaining,
        "published": len(issue.article_ids or []),
        "threshold": settings.min_publication_score,
        "ai_used": False,
    }
    logger.info("Daily reset completed: %s", result)
    return result

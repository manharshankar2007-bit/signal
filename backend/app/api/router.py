from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.serialize import article_to_out
from app.collectors.worker import CollectionWorkerBusy, collection_worker_status, run_collection
from app.config.settings import settings
from app.database.session import get_db
from app.models import (
    Article,
    Bookmark,
    Category,
    CollectionLog,
    DailyBriefing,
    Entity,
    InfluentialPerson,
    RelatedStory,
    SocialPost,
    Source,
    UserPreference,
)
from app.scheduler.jobs import due_source_slugs, next_source_collection, scheduler_status
from app.schemas.api import (
    ArticleListOut,
    ArticleOut,
    BookmarkIn,
    BookmarkOut,
    BriefingOut,
    CategoryOut,
    CollectRunIn,
    PersonIn,
    PreferencePatch,
    SocialOut,
    SourceCreate,
    SourceOut,
    SourcePatch,
)
from app.services.search import search_articles, search_entities, search_sources
from app.services.ranker import top_developments
from app.services.editorial import ist_day_bounds
from app.services.daily_edition import make_daily_issue

api_router = APIRouter()


def _active_articles(db: Session):
    start, end = ist_day_bounds()
    return (
        db.query(Article)
        .join(Source, Article.source_id == Source.id)
        .filter(Source.enabled.is_(True))
        .filter(Article.importance_score > settings.min_publication_score)
        .filter(
            ((Article.published_at >= start) & (Article.published_at < end))
            | ((Article.published_at.is_(None)) & (Article.collected_at >= start) & (Article.collected_at < end))
        )
    )

@api_router.get("/health")
def health(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "service": "signal",
        "database": True,
        "article_count": _active_articles(db).count(),
        "ai_enabled": False,
        "publication_mode": "deterministic-rules-v1",
        "time": datetime.now(timezone.utc).isoformat(),
    }


@api_router.get("/articles", response_model=ArticleListOut)
def list_articles(
    category: str | None = None,
    source: str | None = None,
    q: str | None = None,
    min_importance: int | None = None,
    country: str | None = None,
    content_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort: str = Query("latest", pattern="^(latest|important|relevant)$"),
    limit: int = Query(40, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows, total = search_articles(
        db,
        q=q,
        category=category,
        source=source,
        min_importance=min_importance,
        country=country,
        content_type=content_type,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    # eager summaries
    ids = [r.id for r in rows]
    if ids:
        rows = (
            _active_articles(db)
            .options(joinedload(Article.summary))
            .filter(Article.id.in_(ids))
            .all()
        )
        order = {i: n for n, i in enumerate(ids)}
        rows.sort(key=lambda a: order.get(a.id, 0))
    return ArticleListOut(
        items=[article_to_out(a) for a in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@api_router.get("/articles/{article_id}", response_model=dict)
def get_article(article_id: str, db: Session = Depends(get_db)):
    article = (
        _active_articles(db)
        .options(joinedload(Article.summary), joinedload(Article.source))
        .filter(Article.id == article_id)
        .first()
    )
    if not article:
        raise HTTPException(404, "Article not found")
    related = []
    if article.related_story_id:
        related = (
            _active_articles(db)
            .options(joinedload(Article.summary))
            .filter(Article.related_story_id == article.related_story_id, Article.id != article.id)
            .limit(8)
            .all()
        )
    from app.models import ArticleEntity

    entities = (
        db.query(Entity)
        .join(ArticleEntity, ArticleEntity.entity_id == Entity.id)
        .filter(ArticleEntity.article_id == article.id)
        .all()
    )
    payload = article_to_out(article).model_dump()
    payload["related"] = [article_to_out(a).model_dump() for a in related]
    payload["entities"] = [{"id": e.id, "name": e.name, "type": e.entity_type} for e in entities]
    payload["source_meta"] = None
    if article.source:
        payload["source_meta"] = {
            "name": article.source.name,
            "credibility": article.source.credibility,
            "notes": article.source.notes,
            "homepage_url": article.source.homepage_url,
            "category": article.source.category,
        }
    return payload


@api_router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.query(Category).order_by(Category.name).all()


@api_router.get("/briefings/today", response_model=BriefingOut | dict)
def briefing_today(generate: bool = False, db: Session = Depends(get_db)):
    today = datetime.now(ZoneInfo(settings.scheduler_timezone)).date().isoformat()
    row = db.query(DailyBriefing).filter(DailyBriefing.briefing_date == today).first()
    current_ids = {item[0] for item in _active_articles(db).with_entities(Article.id).all()}
    if generate or row is None or set(row.article_ids or []) != current_ids:
        row = make_daily_issue(db)
    return row


@api_router.get("/briefings/archive/{issue_date}", response_model=BriefingOut | dict)
def briefing_by_date(issue_date: str, db: Session = Depends(get_db)):
    try:
        parsed = datetime.strptime(issue_date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(400, "Issue date must use YYYY-MM-DD") from exc
    row = db.query(DailyBriefing).filter(DailyBriefing.briefing_date == parsed.isoformat()).first()
    if not row:
        raise HTTPException(404, "Issue not found")
    return row


@api_router.get("/social-intelligence", response_model=list[SocialOut])
def social_intelligence(
    person: str | None = None,
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(SocialPost).join(Article, SocialPost.article_id == Article.id).join(Source, Article.source_id == Source.id).filter(Source.enabled.is_(True)).order_by(SocialPost.reporting_date.desc().nullslast())
    if person:
        q = q.filter(SocialPost.person_name.ilike(f"%{person}%"))
    return q.limit(limit).all()


@api_router.get("/top-developments")
def get_top_developments(limit: int = Query(20, ge=1, le=20), db: Session = Depends(get_db)):
    return top_developments(db, limit=limit)


@api_router.get("/trending")
def trending(db: Session = Depends(get_db)):
    articles = (
        _active_articles(db)
        .filter(Article.importance_score.isnot(None))
        .order_by(Article.importance_score.desc())
        .limit(80)
        .all()
    )
    tags: Counter[str] = Counter()
    for article in articles:
        for tag in article.tags or []:
            tags[str(tag)] += 1
        if article.primary_category:
            tags[article.primary_category] += 1
    return {
        "topics": [{"topic": k, "count": v} for k, v in tags.most_common(16)],
        "stories": [
            {
                "id": a.id,
                "headline": a.headline,
                "importance_score": a.importance_score,
                "source_name": a.source_name,
            }
            for a in articles[:12]
        ],
    }


@api_router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    return [
        {
            **SourceOut.model_validate(source).model_dump(),
            "next_collection_at": next_source_collection(source, now),
        }
        for source in db.query(Source).order_by(Source.name).all()
    ]


@api_router.post("/sources", response_model=SourceOut)
def create_source(payload: SourceCreate, db: Session = Depends(get_db)):
    if db.query(Source).filter(Source.slug == payload.slug).first():
        raise HTTPException(409, "Source slug already exists")
    source = Source(**payload.model_dump())
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@api_router.patch("/sources/{source_id}", response_model=SourceOut)
def patch_source(source_id: str, payload: SourcePatch, db: Session = Depends(get_db)):
    source = db.get(Source, source_id)
    if not source:
        raise HTTPException(404, "Source not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(source, key, value)
    db.commit()
    db.refresh(source)
    return source


@api_router.post("/collect/run")
def collect_run(payload: CollectRunIn | None = None, db: Session = Depends(get_db)):
    payload = payload or CollectRunIn()
    try:
        result = run_collection(db, slugs=payload.slugs)
    except CollectionWorkerBusy as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"collection": result, "queued_for_analysis": False, "ai_used": False, "briefing": None}


@api_router.get("/ai/status")
def ai_status():
    return {"enabled": False, "running": False, "paused": True, "model": None, "message": "SIGNAL runs without AI."}


@api_router.post("/ai/process")
@api_router.post("/ai/pause")
@api_router.post("/ai/resume")
@api_router.post("/ai/retry")
def ai_disabled():
    raise HTTPException(410, "AI processing is disabled; SIGNAL uses deterministic local rules.")


@api_router.get("/scheduler/status")
def get_scheduler_status(db: Session = Depends(get_db)):
    sources = db.query(Source).filter(Source.enabled.is_(True)).order_by(Source.slug).all()
    now = datetime.now(timezone.utc)
    return {
        **scheduler_status(),
        "collection": collection_worker_status(),
        "ai": {"enabled": False, "running": False, "paused": True, "message": "AI disabled"},
        "due_sources": due_source_slugs(db, now),
        "sources": [
            {
                "slug": source.slug,
                "name": source.name,
                "interval_minutes": source.collection_interval_minutes,
                "last_success_at": source.last_success_at,
                "next_collection_at": next_source_collection(source, now),
                "consecutive_failures": source.consecutive_failures,
                "last_error": source.last_error,
            }
            for source in sources
        ],
    }


@api_router.get("/collect/status")
def collect_status(db: Session = Depends(get_db)):
    enabled = {source.slug for source in db.query(Source).filter(Source.enabled.is_(True)).all()}
    last = db.query(CollectionLog).filter(CollectionLog.source_slug.in_(enabled)).order_by(CollectionLog.created_at.desc()).limit(20).all() if enabled else []
    last_success = (
        db.query(func.max(Source.last_success_at)).filter(Source.enabled.is_(True)).scalar()
    )
    return {
        **collection_worker_status(),
        "last_success_at": last_success,
        "recent_logs": [
            {
                "source_slug": log.source_slug,
                "status": log.status,
                "items_saved": log.items_saved,
                "duplicates_skipped": log.duplicates_skipped,
                "error_message": log.error_message,
                "finished_at": log.finished_at,
            }
            for log in last
        ],
    }


@api_router.get("/search")
def search(
    q: str = Query(..., min_length=1),
    category: str | None = None,
    source: str | None = None,
    min_importance: int | None = None,
    country: str | None = None,
    content_type: str | None = None,
    sort: str = "latest",
    limit: int = 30,
    db: Session = Depends(get_db),
):
    articles, total = search_articles(
        db,
        q=q,
        category=category,
        source=source,
        min_importance=min_importance,
        country=country,
        content_type=content_type,
        sort=sort,
        limit=limit,
    )
    return {
        "articles": [article_to_out(a).model_dump() for a in articles],
        "total": total,
        "entities": [{"id": e.id, "name": e.name, "type": e.entity_type} for e in search_entities(db, q)],
        "sources": [{"id": s.id, "name": s.name, "slug": s.slug} for s in search_sources(db, q)],
        "people": [
            {"id": p.id, "name": p.name, "organisation": p.organisation}
            for p in db.query(InfluentialPerson).filter(InfluentialPerson.name.ilike(f"%{q}%")).limit(10)
        ],
    }


@api_router.post("/bookmarks", response_model=BookmarkOut)
def add_bookmark(payload: BookmarkIn, db: Session = Depends(get_db)):
    article = db.get(Article, payload.article_id)
    if not article:
        raise HTTPException(404, "Article not found")
    existing = db.query(Bookmark).filter(Bookmark.article_id == payload.article_id).first()
    if existing:
        return existing
    row = Bookmark(article_id=payload.article_id, note=payload.note)
    article.bookmarked = True
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@api_router.delete("/bookmarks/{article_id}")
def remove_bookmark(article_id: str, db: Session = Depends(get_db)):
    row = db.query(Bookmark).filter(Bookmark.article_id == article_id).first()
    if row:
        db.delete(row)
    article = db.get(Article, article_id)
    if article:
        article.bookmarked = False
    db.commit()
    return {"ok": True}


@api_router.get("/bookmarks")
def list_bookmarks(db: Session = Depends(get_db)):
    ids = [b.article_id for b in db.query(Bookmark).order_by(Bookmark.created_at.desc()).all()]
    if not ids:
        return {"items": [], "total": 0}
    rows = (
        _active_articles(db)
        .options(joinedload(Article.summary))
        .filter(Article.id.in_(ids))
        .all()
    )
    order = {i: n for n, i in enumerate(ids)}
    rows.sort(key=lambda a: order.get(a.id, 0))
    return {"items": [article_to_out(a).model_dump() for a in rows], "total": len(rows)}


@api_router.get("/overview")
def overview(db: Session = Depends(get_db)):
    now_local = datetime.now(ZoneInfo(settings.scheduler_timezone))
    today = now_local.date()
    start = now_local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    collected_today = _active_articles(db).filter(Article.collected_at >= start).count()
    last_success = db.query(func.max(Source.last_success_at)).filter(Source.enabled.is_(True)).scalar()
    by_cat = (
        _active_articles(db)
        .with_entities(Article.primary_category, func.count(Article.id))
        .group_by(Article.primary_category)
        .all()
    )
    important = (
        _active_articles(db)
        .options(joinedload(Article.summary))
        .order_by(Article.importance_score.desc().nullslast(), Article.published_at.desc())
        .limit(8)
        .all()
    )
    recent = (
        _active_articles(db)
        .options(joinedload(Article.summary))
        .order_by(Article.collected_at.desc())
        .limit(8)
        .all()
    )
    today_key = today.isoformat()
    briefing = db.query(DailyBriefing).filter(DailyBriefing.briefing_date == today_key).first()
    active_ids = {row[0] for row in _active_articles(db).with_entities(Article.id).all()}
    if briefing is None or set(briefing.article_ids or []) != active_ids:
        briefing = make_daily_issue(db)
    return {
        "date": today.isoformat(),
        "last_success_at": last_success,
        "collected_today": collected_today,
        "total_articles": _active_articles(db).count(),
        "category_distribution": [{"category": c or "uncategorised", "count": n} for c, n in by_cat],
        "important": [article_to_out(a).model_dump() for a in important],
        "recent": [article_to_out(a).model_dump() for a in recent],
        "briefing": BriefingOut.model_validate(briefing).model_dump() if briefing else None,
        "mock": False,
    }


@api_router.get("/preferences")
def get_preferences(db: Session = Depends(get_db)):
    rows = db.query(UserPreference).all()
    return {row.key: row.value for row in rows}


@api_router.patch("/preferences")
def patch_preferences(payload: PreferencePatch, db: Session = Depends(get_db)):
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        row = db.query(UserPreference).filter(UserPreference.key == key).first()
        if row:
            row.value = value
        else:
            db.add(UserPreference(key=key, value=value))
    db.commit()
    return get_preferences(db)


@api_router.get("/people")
def list_people(db: Session = Depends(get_db)):
    return db.query(InfluentialPerson).order_by(InfluentialPerson.name).all()


@api_router.post("/people")
def add_person(payload: PersonIn, db: Session = Depends(get_db)):
    if db.query(InfluentialPerson).filter(InfluentialPerson.name == payload.name).first():
        raise HTTPException(409, "Person already exists")
    person = InfluentialPerson(**payload.model_dump())
    db.add(person)
    db.commit()
    db.refresh(person)
    return person


@api_router.patch("/people/{person_id}")
def patch_person(person_id: str, payload: PersonIn, db: Session = Depends(get_db)):
    person = db.get(InfluentialPerson, person_id)
    if not person:
        raise HTTPException(404)
    for key, value in payload.model_dump().items():
        setattr(person, key, value)
    db.commit()
    db.refresh(person)
    return person

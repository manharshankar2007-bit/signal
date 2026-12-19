from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.collectors.urls import fingerprint
from app.config.settings import settings
from app.models import Article, DailyBriefing, Source
from app.services.daily_edition import daily_reset


def test_collection_endpoint_never_starts_ai_or_briefing(client, monkeypatch):
    import app.api.router as routes

    monkeypatch.setattr(routes, "run_collection", lambda _db, slugs=None: {"saved": 0, "slugs": slugs})
    response = client.post("/api/collect/run", json={"slugs": ["techcrunch"]})
    assert response.status_code == 200
    assert response.json()["collection"]["saved"] == 0
    assert response.json()["ai_used"] is False
    assert "ai" not in response.json()
    assert response.json()["briefing"] is None


def test_ai_process_pause_resume_and_retry_are_disabled(client):
    assert client.get("/api/ai/status").json()["enabled"] is False
    for endpoint in ("process", "pause", "resume", "retry"):
        response = client.post(f"/api/ai/{endpoint}", json={"limit": 2})
        assert response.status_code == 410


def test_briefing_is_generated_by_local_rules(client):
    from app.database.session import SessionLocal
    db = SessionLocal()
    source = db.query(Source).filter(Source.slug == "techcrunch").one()
    now = datetime.now(timezone.utc)
    url = "https://example.com/rate-policy"
    db.add(Article(
        canonical_url=url,
        url=url,
        headline="Central bank raises interest rates to contain inflation",
        source_id=source.id,
        source_name=source.name,
        source_type="rss",
        published_at=now,
        collected_at=now,
        excerpt="The central bank raised interest rates in a policy decision to contain inflation and support currency stability.",
        content_fingerprint=fingerprint(url, "Central bank raises interest rates to contain inflation"),
        primary_category="finance",
        importance_score=92,
    ))
    db.commit()
    db.close()

    response = client.get("/api/briefings/today?generate=true")
    assert response.status_code == 200
    assert response.json()["briefing_date"] == datetime.now(ZoneInfo(settings.scheduler_timezone)).date().isoformat()
    db = SessionLocal()
    row = db.query(DailyBriefing).one()
    assert row.model_name == "deterministic-rules-v1"
    db.close()


def test_daily_reset_removes_old_news_and_keeps_only_qualified_current_articles(client):
    from app.database.session import SessionLocal
    db = SessionLocal()
    source = db.query(Source).filter(Source.slug == "techcrunch").one()
    now = datetime.now(timezone.utc)
    current_url = "https://example.com/current-policy"
    old_url = "https://example.com/old-story"
    current = Article(
        canonical_url=current_url,
        url=current_url,
        headline="Central bank raises interest rates to contain inflation",
        source_id=source.id,
        source_name=source.name,
        source_type="rss",
        published_at=now,
        collected_at=now,
        excerpt="The central bank raised interest rates in a major policy decision to contain inflation and protect currency stability.",
        content_fingerprint=fingerprint(current_url, "Central bank raises interest rates to contain inflation"),
        primary_category="finance",
    )
    old = Article(
        canonical_url=old_url,
        url=old_url,
        headline="Celebrity wedding announcement",
        source_id=source.id,
        source_name=source.name,
        source_type="rss",
        published_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        collected_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        excerpt="A personal announcement.",
        content_fingerprint=fingerprint(old_url, "Celebrity wedding announcement"),
        primary_category="general",
    )
    db.add_all([current, old])
    db.commit()
    today = now.astimezone(ZoneInfo(settings.scheduler_timezone)).date()
    result = daily_reset(db, today)
    retained = db.query(Article).all()
    assert result["ai_used"] is False
    assert result["deleted"] == 1
    assert len(retained) == 1
    assert retained[0].id == current.id
    assert retained[0].importance_score > settings.min_publication_score
    db.close()

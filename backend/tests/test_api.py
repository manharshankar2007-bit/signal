from app.collectors.urls import canonicalize_url, fingerprint
from app.models import Article, Source
from datetime import datetime, timezone


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_sources_seeded(client):
    response = client.get("/api/sources")
    assert response.status_code == 200
    slugs = {row["slug"] for row in response.json()}
    assert "techcrunch" in slugs
    assert "hacker-news" in slugs


def test_duplicate_detection_and_articles(client):
    from app.database.session import SessionLocal

    db = SessionLocal()
    source = db.query(Source).filter(Source.slug == "techcrunch").one()
    url = "https://example.com/story-1?utm_source=rss"
    canonical = canonicalize_url(url)
    now = datetime.now(timezone.utc)
    article = Article(
        canonical_url=canonical,
        url=url,
        headline="Example story",
        source_id=source.id,
        source_name=source.name,
        source_type="rss",
        published_at=now,
        collected_at=now,
        excerpt="A permitted excerpt.",
        content_fingerprint=fingerprint(canonical, "Example story"),
        primary_category="technology",
        importance_score=87,
    )
    db.add(article)
    db.commit()
    db.close()

    listed = client.get("/api/articles")
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] >= 1
    article_id = body["items"][0]["id"]

    detail = client.get(f"/api/articles/{article_id}")
    assert detail.status_code == 200
    assert detail.json()["headline"] == "Example story"

    book = client.post("/api/bookmarks", json={"article_id": article_id})
    assert book.status_code == 200
    marks = client.get("/api/bookmarks")
    assert marks.json()["total"] == 1

    search = client.get("/api/search", params={"q": "Example"})
    assert search.status_code == 200
    assert search.json()["total"] >= 1


def test_toggle_source(client):
    sources = client.get("/api/sources").json()
    row = sources[0]
    patched = client.patch(f"/api/sources/{row['id']}", json={"enabled": False})
    assert patched.status_code == 200
    assert patched.json()["enabled"] is False


def test_ai_processing_endpoint_is_disabled(client):
    status = client.get("/api/ai/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is False
    assert status.json()["running"] is False

    for endpoint in ("process", "pause", "resume", "retry"):
        response = client.post(f"/api/ai/{endpoint}", json={"limit": 1})
        assert response.status_code == 410

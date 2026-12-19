from __future__ import annotations

import logging
import re
import time
from difflib import SequenceMatcher
from datetime import timedelta
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.collectors.arxiv import collect_arxiv
from app.collectors.hackernews import collect_hackernews
from app.collectors.producthunt import collect_producthunt
from app.collectors.regulatory import collect_regulatory
from app.collectors.rss import collect_rss
from app.collectors.types import CollectedItem, CollectionResult
from app.collectors.urls import canonicalize_url, fingerprint
from app.collectors.webpage import collect_webpage
from app.models import Article, CollectionLog, Source
from app.config.settings import settings
from app.services.editorial import score_feed_item

logger = logging.getLogger("signal.collect")

_NEWS_FILLER = {"breaking", "update", "updates", "live", "latest", "watch", "video", "photos", "exclusive", "toi", "times", "india"}
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


def _headline_key(value: str) -> tuple[str, set[str], tuple[str, ...]]:
    normalized = re.sub(r"[^a-z0-9% ]+", " ", value.lower())
    words = [word for word in normalized.split() if word not in _NEWS_FILLER]
    return " ".join(words), set(words), tuple(_NUMBER_RE.findall(normalized))


def _same_development(headline: str, existing: str) -> bool:
    left, left_words, left_numbers = _headline_key(headline)
    right, right_words, right_numbers = _headline_key(existing)
    if not left or not right or left_numbers != right_numbers:
        return False
    overlap = len(left_words & right_words) / max(1, min(len(left_words), len(right_words)))
    return overlap >= 0.82 and SequenceMatcher(None, left, right).ratio() >= 0.86

COLLECTORS = {
    "rss": collect_rss,
    "webpage": collect_webpage,
    "hackernews": collect_hackernews,
    "producthunt": collect_producthunt,
    "arxiv": collect_arxiv,
    "regulatory": collect_regulatory,
}


class CollectionPipeline:
    def __init__(self, db: Session) -> None:
        self.db = db

    def run(self, slugs: list[str] | None = None) -> dict:
        query = self.db.query(Source).filter(Source.enabled.is_(True))
        if slugs:
            query = query.filter(Source.slug.in_(slugs))
        sources = query.all()
        summary = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "sources": [],
            "saved": 0,
            "duplicates": 0,
            "filtered": 0,
            "failed": 0,
        }
        for source in sources:
            result = self.collect_source(source)
            summary["sources"].append(
                {
                    "slug": source.slug,
                    "status": result.status,
                    "found": result.items_found,
                    "error": result.error,
                }
            )
            summary["filtered"] += result.items_filtered
            if result.status != "ok":
                summary["failed"] += 1
        summary["finished_at"] = datetime.now(timezone.utc).isoformat()
        saved = (
            self.db.query(CollectionLog)
            .order_by(CollectionLog.created_at.desc())
            .limit(len(sources) or 1)
            .all()
        )
        summary["saved"] = sum(log.items_saved for log in saved)
        summary["duplicates"] = sum(log.duplicates_skipped for log in saved)
        return summary

    def collect_source(self, source: Source) -> CollectionResult:
        started = datetime.now(timezone.utc)
        t0 = time.perf_counter()
        payload = {
            "slug": source.slug,
            "name": source.name,
            "source_type": source.source_type,
            "category": source.category,
            "homepage_url": source.homepage_url,
            "feed_url": source.feed_url,
            "list_url": source.list_url,
            "country": source.country,
            "language": source.language,
            "extra": source.extra or {},
        }
        collector = COLLECTORS.get(source.source_type, collect_rss)
        result = collector(payload)
        saved = 0
        dupes = 0
        filtered = 0
        if result.status == "ok":
            for item in result.items:
                outcome = self._store_item(source, item)
                if outcome == "saved":
                    saved += 1
                elif outcome == "duplicate":
                    dupes += 1
                elif outcome == "filtered":
                    filtered += 1
            result.items_filtered = filtered
            source.last_success_at = datetime.now(timezone.utc)
            source.consecutive_failures = 0
            source.last_error = None
        else:
            source.consecutive_failures = (source.consecutive_failures or 0) + 1
            source.last_error = (result.error or "unknown error")[:2000]
            logger.warning("Source %s failed: %s", source.slug, result.error)
        source.last_collected_at = datetime.now(timezone.utc)
        finished = datetime.now(timezone.utc)
        log = CollectionLog(
            source_id=source.id,
            source_slug=source.slug,
            status=result.status,
            items_found=result.items_found or len(result.items),
            items_saved=saved,
            duplicates_skipped=dupes,
            error_message=result.error,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            started_at=started,
            finished_at=finished,
        )
        self.db.add(log)
        self.db.commit()
        return result

    def _store_item(self, source: Source, item: CollectedItem) -> str:
        canonical = canonicalize_url(item.url)
        digest = fingerprint(canonical, item.headline, item.excerpt)
        extra = source.extra or {}
        body = None if extra.get("headline_only") else (item.raw_text or item.excerpt)
        assessed = score_feed_item(item.headline, body, source.credibility or 70, item.published_at)
        if assessed["score"] <= settings.min_publication_score:
            return "filtered"
        if not extra.get("headline_only") and len((body or "").strip()) < settings.min_analysis_text_chars:
            return "filtered"
        existing = (
            self.db.query(Article)
            .filter((Article.canonical_url == canonical) | (Article.content_fingerprint == digest))
            .first()
        )
        if existing:
            # A feed may add an excerpt to an item on a later refresh. Preserve
            # that new permitted context and make it eligible for analysis.
            body = item.raw_text or item.excerpt
            if not (source.extra or {}).get("headline_only") and body and len(body.strip()) >= settings.min_analysis_text_chars and not (existing.raw_text or existing.excerpt):
                existing.excerpt = (item.excerpt or "")[:4000] or None
                existing.raw_text = (item.raw_text or "")[:8000] or None
                existing.processing_status = "collected"
                self.db.commit()
            return "duplicate"
        # TOI often repeats a developing item in its recent feed with small
        # headline edits. Suppress close same-source headlines from the last day;
        # changed figures remain separate developments.
        recent_cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        recent = (
            self.db.query(Article.headline)
            .filter(Article.source_id == source.id, Article.collected_at >= recent_cutoff)
            .order_by(Article.collected_at.desc())
            .limit(250)
            .all()
        )
        if any(_same_development(item.headline, row[0]) for row in recent):
            return "duplicate"
        if extra.get("headline_only"):
            corroborating = self.db.query(Article).filter(
                Article.source_id != source.id,
                Article.importance_score > settings.min_publication_score,
                Article.published_at >= datetime.now(timezone.utc) - timedelta(hours=24),
            ).all()
            if not any(_same_development(item.headline, candidate.headline) for candidate in corroborating):
                return "filtered"
        processing_status = "headline_only" if extra.get("headline_only") else "collected"
        article = Article(
            canonical_url=canonical,
            url=item.url,
            headline=item.headline[:500],
            source_id=source.id,
            source_name=item.source_name,
            source_type=item.source_type,
            published_at=item.published_at,
            collected_at=datetime.now(timezone.utc),
            raw_text=(item.raw_text or "")[:8000] or None if body else None,
            excerpt=(item.excerpt or "")[:4000] or None if body else None,
            language=item.language,
            author=item.author,
            country=item.country or source.country,
            content_type=item.content_type,
            processing_status=processing_status,
            content_fingerprint=digest,
            primary_category=assessed["category"],
            subcategories=assessed["subcategories"],
            event_importance=assessed["components"]["real_world_significance"],
            relevance_score=assessed["components"]["editorial_relevance"],
            source_credibility=float(source.credibility),
            corroboration_score=assessed["corroboration_signal"],
            recency_score=assessed["timeliness"],
            importance_score=assessed["score"],
            scoring_explanation=(
                "Deterministic local score; no AI. "
                + "; ".join(
                    f"{name} {assessed['components'][name]:.0f}×{assessed['weights'][name]:.0%}={assessed['contributions'][name]:.2f}"
                    for name in assessed["components"]
                )
            )[:2500],
        )
        self.db.add(article)
        try:
            self.db.flush()
            return "saved"
        except IntegrityError:
            self.db.rollback()
            return "duplicate"

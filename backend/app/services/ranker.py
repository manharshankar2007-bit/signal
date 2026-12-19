from __future__ import annotations

import re
from zoneinfo import ZoneInfo
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from urllib.parse import urlsplit

from sqlalchemy.orm import Session, joinedload

from app.config.settings import settings
from app.models import Article, Source
from app.services.editorial import article_local_date, classify_editorial, ist_day_bounds, score_article, score_components

STOP = {
    "about", "after", "again", "also", "amid", "among", "because", "been", "before", "being", "between",
    "could", "from", "have", "into", "just", "more", "most", "over", "said", "says", "than", "that",
    "their", "them", "there", "these", "they", "this", "those", "through", "under", "were", "what",
    "when", "where", "which", "while", "with", "would", "will", "into", "after", "about", "report",
}
MIN_SCORE = 80
MAX_PER_CATEGORY = 6


def _tokens(value: str | None) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", (value or "").lower()) if len(word) > 2 and word not in STOP}


def _text(article: Article) -> str:
    return " ".join([article.headline or "", article.excerpt or "", article.raw_text or ""])


def _same_development(left: Article, right: Article) -> bool:
    a, b = _tokens(_text(left)), _tokens(_text(right))
    if not a or not b:
        return False
    numbers_a = set(re.findall(r"\d+(?:[.,]\d+)?", _text(left)))
    numbers_b = set(re.findall(r"\d+(?:[.,]\d+)?", _text(right)))
    if numbers_a and numbers_b and numbers_a != numbers_b:
        shared = numbers_a & numbers_b
        if not shared:
            return False
    overlap = len(a & b) / max(1, len(a | b))
    title_ratio = SequenceMatcher(None, " ".join(sorted(_tokens(left.headline))), " ".join(sorted(_tokens(right.headline)))).ratio()
    return overlap >= 0.22 or title_ratio >= 0.78


def _cluster(articles: list[Article]) -> list[list[Article]]:
    groups: list[list[Article]] = []
    for article in sorted(articles, key=lambda row: (row.importance_score or 0, row.published_at or row.collected_at), reverse=True):
        matches = [i for i, group in enumerate(groups) if any(_same_development(article, other) for other in group)]
        if not matches:
            groups.append([article])
            continue
        first = matches[0]
        groups[first].append(article)
        for index in reversed(matches[1:]):
            groups[first].extend(groups.pop(index))
    return groups


def _publisher_group(article: Article) -> str:
    source = article.source
    extra = (source.extra or {}) if source else {}
    if extra.get("publisher_group"):
        return str(extra["publisher_group"]).lower()
    return (urlsplit(article.url).hostname or article.source_name).removeprefix("www.").lower()


def _facts(article: Article) -> list[str]:
    text = article.raw_text or article.excerpt or ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    facts = [sentence.strip() for sentence in sentences if re.search(r"\d|%|\$|₹|€|£", sentence)]
    return facts[:6] or ([sentences[0].strip()] if sentences and sentences[0].strip() else [])


def _build_story(group: list[Article]) -> dict | None:
    if not group:
        return None
    publisher_groups: dict[str, float] = {}
    for article in group:
        if article.source:
            publisher = _publisher_group(article)
            publisher_groups[publisher] = max(publisher_groups.get(publisher, 0), float(article.source.credibility or 70))
    independent_count = max(1, len(publisher_groups))
    scored_rows = [(article, score_article(article, independent_publishers=independent_count)) for article in group]
    lead, scored = max(scored_rows, key=lambda item: (item[1]["score"], len(_text(item[0])), item[0].published_at or item[0].collected_at))
    pinned = False
    score = int(scored["score"])
    if score <= MIN_SCORE:
        return None
    headline = lead.headline
    category, _ = classify_editorial(_text(lead), lead.primary_category)
    reports = []
    seen_urls = set()
    for article in sorted(group, key=lambda row: row.published_at or row.collected_at, reverse=True):
        if article.url in seen_urls:
            continue
        seen_urls.add(article.url)
        reports.append({
            "name": article.source.name if article.source else article.source_name,
            "url": article.url,
            "headline": article.headline,
            "publisher_group": _publisher_group(article),
            "published_at": article.published_at.isoformat() if article.published_at else None,
            "headline_only": bool(((article.source.extra or {}).get("headline_only")) if article.source else False),
        })
    exact_total = sum(scored["contributions"].values())
    body = lead.raw_text or lead.excerpt or ""
    breakdown = [
        {"key": key, "label": key.replace("_", " ").title(), "score": scored["components"][key], "weight": scored["weights"][key], "points": scored["contributions"][key]}
        for key in scored["components"]
    ]
    return {
        "id": lead.related_story_id or lead.id,
        "headline": headline,
        "score": score,
        "category": category,
        "what_happened": body[:1000],
        "why_it_matters": f"Selected for SIGNAL’s {category.replace('_', ' ')} coverage because the source text matches high-impact development signals. Fixed local score: {exact_total:.2f}/100; no AI analysis used.",
        "key_facts": _facts(lead),
        "analysis_or_speculation": [],
        "consequences": "",
        "watch_next": "Open the original reporting for updates and any official follow-up.",
        "score_breakdown": breakdown,
        "ranking_explanation": f"{exact_total:.2f}/100 before display rounding. Fixed six-part rubric; {independent_count} independent publisher group(s), {len(group)} linked report(s). No AI used.",
        "user_exception": False,
        "independent_sources": independent_count,
        "report_count": len(group),
        "evidence_confidence": min(100, int(len(body) / 4)),
        "sources": reports,
        "_sort_values": scored["contributions"],
        "_pinned": pinned,
    }


def top_developments(db: Session, limit: int = 20) -> dict:
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo(settings.scheduler_timezone)).date()
    start, end = ist_day_bounds(today)
    sources = db.query(Source).filter(Source.enabled.is_(True)).all()
    if not sources:
        return {"items": [], "eligible_story_count": 0, "minimum_score": MIN_SCORE, "generated_at": now.isoformat(), "ai_used": False}
    active_ids = [source.id for source in sources]
    rows = (
        db.query(Article)
        .options(joinedload(Article.source))
        .filter(Article.source_id.in_(active_ids))
        .filter(
            (Article.published_at >= start) & (Article.published_at < end)
            | ((Article.published_at.is_(None)) & (Article.collected_at >= start) & (Article.collected_at < end))
        )
        .order_by(Article.importance_score.desc().nullslast(), Article.published_at.desc().nullslast())
        .limit(500)
        .all()
    )
    eligible = [article for article in rows if (article.importance_score or 0) > MIN_SCORE]
    candidates = []
    for group in _cluster(eligible):
        story = _build_story(group)
        if story:
            candidates.append(story)
    candidates.sort(key=lambda story: (story["score"], sum(story["_sort_values"].values()), story["headline"]), reverse=True)
    per_category: Counter[str] = Counter()
    selected = []
    cap = max(1, min(20, limit))
    for story in candidates:
        if per_category[story["category"]] >= MAX_PER_CATEGORY:
            continue
        per_category[story["category"]] += 1
        story.pop("_sort_values", None)
        story.pop("_pinned", None)
        selected.append(story)
        if len(selected) >= cap:
            break
    for index, story in enumerate(selected, 1):
        story["rank"] = index
    if selected:
        first = selected[0]
        tenth = next((story for story in selected if story["rank"] == 10), None)
        first["comparison_to_rank_10"] = (
            f"{first['score'] - tenth['score']} points above #10 ({tenth['score']}/100)."
            if tenth else f"Only {len(selected)} development(s) currently meet the strict >{MIN_SCORE} threshold."
        )
    return {
        "items": selected,
        "eligible_story_count": len(candidates),
        "minimum_score": MIN_SCORE,
        "category_cap": MAX_PER_CATEGORY,
        "generated_at": now.isoformat(),
        "ai_used": False,
        "scoring_weights": {"real_world_significance": 0.25, "economic_business_impact": 0.20, "long_term_consequences": 0.20, "editorial_relevance": 0.15, "source_credibility_and_corroboration": 0.15, "novelty_and_timeliness": 0.05},
    }

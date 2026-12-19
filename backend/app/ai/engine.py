from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, joinedload

from app.ai.ollama_client import OllamaClient, OllamaError
from app.ai.importance import score_components
from app.ai.schemas import (
    ArticleIntelligenceAI,
    ArticleSummaryAI,
    ClassificationAI,
    DailyBriefingAI,
    ImportanceAI,
    WhyItMattersAI,
)
from app.ai.scoring import final_importance_score, heuristic_scores
from app.config.settings import settings
from app.config.taxonomy import CLASSIFICATION_TAGS
from app.models import Article, DailyBriefing, Entity, ArticleEntity, Summary, Source
from app.services.related import group_related_stories
from app.services.social import match_social_intelligence

logger = logging.getLogger("signal.ai")


class IntelligenceEngine:
    def __init__(self, db: Session, model: str | None = None) -> None:
        self.db = db
        self.client = OllamaClient(model=model)
        self.model_name = self.client.model

    def process_pending(
        self,
        limit: int = 12,
        retry_heuristic: bool = False,
        failed_only: bool = False,
    ) -> dict:
        # Assign corroboration groups before scoring new items so independent reports count.
        group_related_stories(self.db)
        statuses = ["ai_failed"] if failed_only else ["collected", "ai_failed"]
        if retry_heuristic:
            statuses.append("heuristic")
        now = datetime.now(timezone.utc)
        enabled_sources = self.db.query(Source).filter(Source.enabled.is_(True)).all()
        eligible_sources = [source for source in enabled_sources if (source.extra or {}).get("analysis_allowed", True)]
        freshness = []
        for source in eligible_sources:
            max_age = int((source.extra or {}).get("max_article_age_hours") or 0)
            clause = Article.source_id == source.id
            if max_age:
                cutoff = now - timedelta(hours=max_age)
                clause = and_(clause, or_(Article.published_at >= cutoff, (Article.published_at.is_(None) & (Article.collected_at >= cutoff))))
            freshness.append(clause)
        if not freshness:
            articles = []
        else:
            articles = (
                self.db.query(Article)
                .filter(Article.source_id.in_([source.id for source in eligible_sources]))
                .filter(or_(*freshness))
                .filter(Article.processing_status.in_(statuses))
                .filter(or_(Article.ai_retry_at.is_(None), Article.ai_retry_at <= now))
                .filter(or_(func.length(Article.raw_text) >= settings.min_analysis_text_chars, func.length(Article.excerpt) >= settings.min_analysis_text_chars))
                .order_by(Article.collected_at.desc())
                .limit(limit)
                .all()
            )
        processed = 0
        failed = 0
        skipped = 0
        ai_ok = settings.ai_enabled and self.client.available()
        for article in articles:
            try:
                self._score(article)
                if ai_ok:
                    self._analyze(article)
                    article.processing_status = "analysed"
                    article.ai_attempts = 0
                    article.ai_retry_at = None
                else:
                    self._fallback_classify(article)
                    article.processing_status = "heuristic"
                    article.ai_attempts = 0
                    article.ai_retry_at = None
                    skipped += 1
                processed += 1
                self.db.commit()
            except Exception as exc:  # noqa: BLE001
                self.db.rollback()
                article = self.db.get(Article, article.id)
                if article:
                    article.processing_status = "ai_failed"
                    article.ai_attempts = int(article.ai_attempts or 0) + 1
                    delay_minutes = min(360, 5 * (2 ** min(article.ai_attempts - 1, 6)))
                    article.ai_retry_at = datetime.now(timezone.utc) + timedelta(minutes=delay_minutes)
                    article.scoring_explanation = str(exc)[:1500]
                    self.db.commit()
                failed += 1
                logger.warning("AI failed for %s: %s", article.id if article else "?", exc)
        match_social_intelligence(self.db)
        group_related_stories(self.db)
        self.db.commit()
        return {
            "processed": processed,
            "failed": failed,
            "heuristic_only": skipped,
            "ollama": ai_ok,
            "model": self.model_name,
        }

    def _text(self, article: Article) -> str:
        body = article.raw_text or article.excerpt or ""
        if len(body.strip()) < settings.min_analysis_text_chars:
            raise ValueError("Insufficient permitted RSS/article text for analysis")
        return f"HEADLINE: {article.headline}\nSOURCE: {article.source_name}\nURL: {article.url}\nSOURCE TEXT (RSS excerpt or permitted article text; do not infer beyond this):\n{body[:5000]}"

    def _score(
        self,
        article: Article,
        extra_event: int | None = None,
        extra_relevance: float | None = None,
    ) -> None:
        corroboration = 0
        if article.related_story_id:
            count = (
                self.db.query(func.count(Article.id))
                .filter(
                    Article.related_story_id == article.related_story_id,
                    Article.id != article.id,
                )
                .scalar()
            )
            corroboration = int(count or 0)
        scores = heuristic_scores(article, corroboration=corroboration)
        if extra_event is not None:
            scores["event_importance"] = float(max(0, min(100, extra_event)))
        if extra_relevance is not None:
            scores["relevance_score"] = float(max(0, min(100, extra_relevance)))
        scores["importance_score"] = final_importance_score(
            scores["event_importance"],
            scores["relevance_score"],
            scores["source_credibility"],
            scores["corroboration_score"],
            scores["recency_score"],
        )
        if extra_event is not None or extra_relevance is not None:
            scores["scoring_explanation"] += " Local model adjusted event/relevance inputs; all weighted components remain visible."
        for key, value in scores.items():
            setattr(article, key, value)

    def _analyze(self, article: Article) -> None:
        categories = "finance, entrepreneurship, technology, global_affairs, research, india, social_intelligence"
        prompt = (
            "You are a careful editorial analyst for an intelligent business, technology, geopolitics and science magazine. "
            "Use only the supplied RSS excerpt or permitted article text. Never fetch or infer paywalled page content. "
            "Return one concise JSON object matching the requested fields. Do not invent facts, "
            "quotes, numbers, dates, or attributions. Keep summaries brief. Separate directly "
            "supported facts from analysis or speculation. Classify primary_category using only: "
            + categories
            + ". Tags must be chosen from: "
            + ", ".join(CLASSIFICATION_TAGS)
            + ". Score each item conservatively from 0 to 100: event_importance (real-world significance), economic_impact, "
            + "long_term_consequences, relevance to the user's stated interests, novelty, and evidence_confidence. "
            + "Treat 80+ as rare and reserve it for nationally or globally consequential developments. "
            + "Routine daily share-price moves, ordinary small-company contract wins, and market wrap-ups are usually low in real-world significance and long-term consequences unless the supplied text demonstrates a broad structural impact. "
            + "Do not inflate importance just because a headline says shares surged or rallied. "
            + "development_key must be a stable 2-5 word label for the underlying event, not a topic or section. "
            + "Use confirmed facts from the supplied text only; put interpretation in analysis_or_speculation. "
            + "Return valid JSON with exactly these keys: short_headline, concise_summary, development_key, "
            + "key_facts, main_entities, important_numbers, relevant_dates, tags, subcategories, "
            + "primary_category, country_focus, event_importance, economic_impact, long_term_consequences, relevance, novelty, evidence_confidence, scoring_explanation, "
            + "what_happened, why_important, who_affected, implications, watch_next, "
            + "confirmed_facts, analysis_or_speculation. Use strings for text fields, arrays of "
            + "strings for list fields, integer scores from 0 to 100, and null or a short country code "
            + "for country_focus.\n\n"
            + self._text(article)
        )
        result = self.client.generate_json(prompt, ArticleIntelligenceAI)

        summary = article.summary or Summary(article_id=article.id)
        summary.short_headline = result.short_headline[:300]
        summary.concise_summary = result.concise_summary[:4000]
        summary.key_facts = (result.key_facts or result.confirmed_facts)[:10]
        summary.main_entities = result.main_entities[:12]
        summary.important_numbers = result.important_numbers[:12]
        summary.relevant_dates = result.relevant_dates[:12]
        summary.what_happened = result.what_happened[:2000]
        summary.why_important = result.why_important[:2000]
        summary.who_affected = result.who_affected[:2000]
        summary.implications = result.implications[:2000]
        summary.watch_next = result.watch_next[:2000]
        summary.facts_vs_analysis = {
            "confirmed_facts": result.confirmed_facts[:10],
            "analysis_or_speculation": result.analysis_or_speculation[:10],
        }
        summary.model_name = self.model_name
        source = article.source or self.db.get(Source, article.source_id)
        source_credibility = float(source.credibility if source else article.source_credibility or 70)
        scored = score_components(
            significance=result.event_importance,
            economic_impact=result.economic_impact,
            long_term_consequences=result.long_term_consequences,
            relevance=result.relevance,
            novelty=result.novelty,
            source_credibility=source_credibility,
            independent_publishers=1,
            published_at=article.published_at,
        )
        summary.raw_response = result.model_dump()
        summary.raw_response["importance_components"] = scored
        source_text = article.raw_text or article.excerpt or ""
        quality_flags = []
        if len(source_text.strip()) < settings.min_analysis_text_chars:
            quality_flags.append("Short source excerpt; verify against the original link")
        if not result.confirmed_facts:
            quality_flags.append("No source-grounded facts extracted")
        if result.evidence_confidence < 60:
            quality_flags.append("Low model confidence")
        summary.quality_status = "passed" if len(source_text.strip()) >= settings.min_analysis_text_chars and result.confirmed_facts and result.evidence_confidence >= 70 else "review"
        summary.quality_flags = quality_flags
        if article.summary is None:
            self.db.add(summary)

        article.event_importance = float(result.event_importance)
        article.relevance_score = float(result.relevance)
        article.source_credibility = source_credibility
        article.corroboration_score = scored["corroboration_signal"]
        article.recency_score = scored["timeliness"]
        article.importance_score = scored["score"]
        article.scoring_explanation = " ".join(f"{key.replace('_', ' ')} {scored['components'][key]:.0f}×{scored['weights'][key]:.0%}={scored['contributions'][key]:.1f};" for key in scored["components"])
        article.scoring_explanation += f" Total {scored['score']}/100. Unique publisher groups: 1."

        allowed_tags = set(CLASSIFICATION_TAGS)
        article.tags = [tag for tag in result.tags if tag in allowed_tags][:12] or article.tags
        article.subcategories = result.subcategories[:8]
        allowed_categories = {
            "finance", "entrepreneurship", "technology", "global_affairs",
            "research", "india", "social_intelligence",
        }
        if result.primary_category in allowed_categories:
            article.primary_category = result.primary_category
        if result.country_focus and len(result.country_focus) <= 8:
            article.country = result.country_focus

        self._score(article, extra_event=result.event_importance, extra_relevance=result.relevance)
        article.scoring_explanation = (
            (article.scoring_explanation or "") + " Model assessment: " + result.scoring_explanation
        )[:2500]
        self._upsert_entities(article, result.main_entities)

    def _summarise(self, article: Article) -> None:
        prompt = (
            "You are a careful research analyst. Summarise ONLY from the provided text. "
            "Do not invent facts, quotes, numbers, or sources. If the excerpt is thin, say so. "
            "Return JSON with keys: short_headline, concise_summary, key_facts, main_entities, "
            "important_numbers, relevant_dates.\n\n"
            + self._text(article)
        )
        result = self.client.generate_json(prompt, ArticleSummaryAI)
        summary = article.summary or Summary(article_id=article.id)
        summary.short_headline = result.short_headline
        summary.concise_summary = result.concise_summary
        summary.key_facts = result.key_facts
        summary.main_entities = result.main_entities
        summary.important_numbers = result.important_numbers
        summary.relevant_dates = result.relevant_dates
        summary.model_name = self.model_name
        summary.raw_response = result.model_dump()
        if article.summary is None:
            self.db.add(summary)
        self._upsert_entities(article, result.main_entities)

    def _classify(self, article: Article) -> None:
        prompt = (
            "Classify this article. tags must be a subset of: "
            + ", ".join(CLASSIFICATION_TAGS)
            + ". primary_category must be one of: finance, entrepreneurship, technology, "
            "global_affairs, research, india, social_intelligence.\n"
            "Return JSON: tags, subcategories, primary_category, country_focus.\n\n"
            + self._text(article)
        )
        result = self.client.generate_json(prompt, ClassificationAI)
        allowed = set(CLASSIFICATION_TAGS)
        article.tags = [tag for tag in result.tags if tag in allowed] or article.tags
        article.subcategories = result.subcategories[:8]
        if result.primary_category:
            article.primary_category = result.primary_category
        if result.country_focus and len(result.country_focus) <= 8:
            article.country = result.country_focus

    def _why(self, article: Article) -> None:
        prompt = (
            "Explain why this development matters. Separate confirmed facts from analysis. "
            "If information is insufficient, say so explicitly. Do not fabricate. "
            "Return JSON keys: what_happened, why_important, who_affected, implications, "
            "watch_next, confirmed_facts, analysis_or_speculation.\n\n"
            + self._text(article)
        )
        result = self.client.generate_json(prompt, WhyItMattersAI)
        summary = article.summary or Summary(article_id=article.id)
        summary.what_happened = result.what_happened
        summary.why_important = result.why_important
        summary.who_affected = result.who_affected
        summary.implications = result.implications
        summary.watch_next = result.watch_next
        summary.facts_vs_analysis = {
            "confirmed_facts": result.confirmed_facts,
            "analysis_or_speculation": result.analysis_or_speculation,
        }
        summary.model_name = self.model_name
        if article.summary is None:
            self.db.add(summary)
        if settings.ai_enabled:
            try:
                score = self.client.generate_json(
                    "Score event importance and personal-intel relevance 0-100. "
                    "Ignore likes/virality. JSON: event_importance, relevance, explanation.\n\n"
                    + self._text(article),
                    ImportanceAI,
                )
                self._score(
                    article,
                    extra_event=score.event_importance,
                    extra_relevance=score.relevance,
                )
                article.scoring_explanation = (
                    (article.scoring_explanation or "") + " AI: " + score.explanation
                )[:2000]
            except OllamaError:
                pass

    def _fallback_classify(self, article: Article) -> None:
        text = f"{article.headline} {article.excerpt or ''}".lower()
        tags = []
        mapping = [
            ("Artificial Intelligence", ["ai", "openai", "model", "llm", "anthropic"]),
            ("Stock Markets", ["stock", "sensex", "nifty", "nasdaq", "markets"]),
            ("Startup Funding", ["funding", "raises", "series", "seed"]),
            ("India", ["india", "rbi", "sebi", "mumbai", "nse"]),
            ("Research", ["arxiv", "paper", "study"]),
            ("Venture Capital", ["vc", "a16z", "venture"]),
        ]
        for tag, keys in mapping:
            if any(k in text for k in keys):
                tags.append(tag)
        article.tags = tags or article.tags

    def _upsert_entities(self, article: Article, names: list[str]) -> None:
        for name in names[:10]:
            normalized = name.strip().lower()
            if not normalized:
                continue
            entity = (
                self.db.query(Entity)
                .filter(Entity.normalized_name == normalized, Entity.entity_type == "topic")
                .first()
            )
            if not entity:
                entity = Entity(name=name.strip(), normalized_name=normalized, entity_type="topic")
                self.db.add(entity)
                self.db.flush()
            exists = (
                self.db.query(ArticleEntity)
                .filter(ArticleEntity.article_id == article.id, ArticleEntity.entity_id == entity.id)
                .first()
            )
            if not exists:
                self.db.add(ArticleEntity(article_id=article.id, entity_id=entity.id))

    def generate_briefing(self, day: date | None = None) -> DailyBriefing:
        day = day or datetime.now(ZoneInfo(settings.scheduler_timezone)).date()
        key = day.isoformat()
        existing = self.db.query(DailyBriefing).filter(DailyBriefing.briefing_date == key).first()
        threshold = settings.min_importance_for_briefing
        articles = (
            self.db.query(Article)
            .join(Summary, Summary.article_id == Article.id)
            .options(joinedload(Article.summary))
            .filter(Article.importance_score >= threshold)
            .filter(Article.processing_status == "analysed")
            .filter(Summary.quality_status == "passed")
            .order_by(Article.importance_score.desc(), Article.published_at.desc())
            .limit(40)
            .all()
        )
        # Deduplicate by related_story_id so one event is not repeated.
        seen_stories: set[str] = set()
        unique: list[Article] = []
        for article in articles:
            if article.related_story_id and article.related_story_id in seen_stories:
                continue
            if article.related_story_id:
                seen_stories.add(article.related_story_id)
            unique.append(article)
        grouped: dict[str, list[Article]] = {}
        for article in unique:
            grouped.setdefault(article.primary_category or "general", []).append(article)
        sections = []
        used_ids: list[str] = []
        for category, group in grouped.items():
            bullets = []
            ids = []
            for article in group[:6]:
                summary = article.summary.concise_summary if article.summary else article.excerpt
                line = f"{article.headline} ({article.source_name})"
                if summary:
                    line += f" — {summary[:180]}"
                bullets.append(line)
                ids.append(article.id)
                used_ids.append(article.id)
            sections.append({"category": category, "bullets": bullets, "article_ids": ids})
        intro = f"{len(used_ids)} developments scored above {threshold}."
        if settings.ai_enabled and self.client.available() and unique:
            catalog = "\n".join(
                f"- id={a.id} cat={a.primary_category} src={a.source_name} {a.headline}"
                for a in unique[:25]
            )
            try:
                ai = self.client.generate_json(
                    "Write a daily intelligence briefing. Do not invent items. Use only the listed articles. "
                    "Avoid repeating the same event in multiple sections. "
                    "JSON: title, intro, sections[{category, bullets, article_ids}].\n\n"
                    + catalog,
                    DailyBriefingAI,
                )
                intro = ai.intro
                title = ai.title
                if ai.sections:
                    sections = [s.model_dump() for s in ai.sections]
            except OllamaError:
                title = f"SIGNAL Daily Briefing — {key}"
        else:
            title = f"SIGNAL Daily Briefing — {key}"
        if existing:
            existing.title = title
            existing.intro = intro
            existing.sections = sections
            existing.article_ids = used_ids
            existing.model_name = self.model_name
            briefing = existing
        else:
            briefing = DailyBriefing(
                briefing_date=key,
                title=title,
                intro=intro,
                sections=sections,
                article_ids=used_ids,
                model_name=self.model_name,
            )
            self.db.add(briefing)
        self.db.commit()
        self.db.refresh(briefing)
        return briefing

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class SourceOut(BaseModel):
    id: str
    slug: str
    name: str
    source_type: str
    category: str
    homepage_url: str | None
    feed_url: str | None
    country: str | None
    credibility: int
    enabled: bool
    collection_interval_minutes: int = 60
    notes: str | None
    last_collected_at: datetime | None
    last_success_at: datetime | None
    consecutive_failures: int
    last_error: str | None
    next_collection_at: datetime | None = None

    model_config = {"from_attributes": True}


class SourceCreate(BaseModel):
    slug: str
    name: str
    source_type: str = "rss"
    category: str
    homepage_url: str | None = None
    feed_url: str | None = None
    list_url: str | None = None
    country: str | None = None
    language: str = "en"
    credibility: int = 70
    enabled: bool = True
    collection_interval_minutes: int = Field(default=60, ge=15, le=1440)
    notes: str | None = None


class SourcePatch(BaseModel):
    name: str | None = None
    enabled: bool | None = None
    feed_url: str | None = None
    credibility: int | None = None
    notes: str | None = None
    category: str | None = None
    collection_interval_minutes: int | None = Field(default=None, ge=15, le=1440)


class SummaryOut(BaseModel):
    short_headline: str | None = None
    concise_summary: str | None = None
    key_facts: list | None = None
    main_entities: list | None = None
    important_numbers: list | None = None
    relevant_dates: list | None = None
    what_happened: str | None = None
    why_important: str | None = None
    who_affected: str | None = None
    implications: str | None = None
    watch_next: str | None = None
    facts_vs_analysis: dict | None = None
    model_name: str | None = None
    quality_status: str = "pending"
    quality_flags: list | None = None

    model_config = {"from_attributes": True}


class ArticleOut(BaseModel):
    id: str
    headline: str
    url: str
    canonical_url: str
    source_name: str
    source_type: str
    published_at: datetime | None
    collected_at: datetime
    excerpt: str | None
    author: str | None
    language: str
    country: str | None
    content_type: str
    processing_status: str
    ai_attempts: int = 0
    ai_retry_at: datetime | None = None
    primary_category: str | None
    tags: list | None
    subcategories: list | None
    importance_score: int | None
    event_importance: float | None
    source_credibility: float | None
    relevance_score: float | None
    corroboration_score: float | None
    recency_score: float | None
    scoring_explanation: str | None
    bookmarked: bool
    related_story_id: str | None
    summary: SummaryOut | None = None

    model_config = {"from_attributes": True}


class ArticleListOut(BaseModel):
    items: list[ArticleOut]
    total: int
    limit: int
    offset: int


class CategoryOut(BaseModel):
    id: str
    slug: str
    name: str
    parent_slug: str | None
    description: str | None

    model_config = {"from_attributes": True}


class SocialOut(BaseModel):
    id: str
    person_name: str
    original_post_url: str | None
    platform: str | None
    reporting_publication: str
    reporting_date: datetime | None
    topic: str | None
    summary: str | None
    context: str | None
    statement_source: str | None
    is_direct_quote: bool
    is_original_social_post: bool
    attribution_note: str
    article_id: str | None

    model_config = {"from_attributes": True}


class BriefingOut(BaseModel):
    id: str
    briefing_date: str
    title: str
    intro: str | None
    sections: list | None
    article_ids: list | None
    model_name: str | None

    model_config = {"from_attributes": True}


class BookmarkIn(BaseModel):
    article_id: str
    note: str | None = None


class BookmarkOut(BaseModel):
    id: str
    article_id: str
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CollectRunIn(BaseModel):
    slugs: list[str] | None = None
    # Kept for backwards-compatible request parsing. Collection never runs AI or briefing work.
    process_ai: bool = False
    generate_briefing: bool = False
    ai_limit: int = 8


class PreferencePatch(BaseModel):
    theme: str | None = None
    ollama_model: str | None = None
    collect_interval_minutes: int | None = None
    relevance_threshold: int | None = None
    enabled_categories: list[str] | None = None


class PersonIn(BaseModel):
    name: str
    aliases: list[str] = Field(default_factory=list)
    roles: list[str] = Field(default_factory=list)
    organisation: str | None = None
    enabled: bool = True


class AIProcessIn(BaseModel):
    limit: int = Field(default=12, ge=1, le=40)
    retry_heuristic: bool = True
    # Briefing generation is intentionally handled by its own scheduled job.
    generate_briefing: bool = False

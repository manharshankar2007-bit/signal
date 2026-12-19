from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database.session import Base


def uuid_str() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Source(Base, TimestampMixin):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    homepage_url: Mapped[str | None] = mapped_column(String(500))
    feed_url: Mapped[str | None] = mapped_column(String(800))
    list_url: Mapped[str | None] = mapped_column(String(800))
    country: Mapped[str | None] = mapped_column(String(8), index=True)
    language: Mapped[str] = mapped_column(String(12), default="en")
    credibility: Mapped[int] = mapped_column(Integer, default=70)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    collection_interval_minutes: Mapped[int] = mapped_column(Integer, default=60, server_default="60")
    notes: Mapped[str | None] = mapped_column(Text)
    last_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    extra: Mapped[dict | None] = mapped_column(JSON)

    articles: Mapped[list[Article]] = relationship(back_populates="source")
    logs: Mapped[list[CollectionLog]] = relationship(back_populates="source")


class Category(Base, TimestampMixin):
    __tablename__ = "categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_slug: Mapped[str | None] = mapped_column(String(80), index=True)
    description: Mapped[str | None] = mapped_column(Text)


class Article(Base, TimestampMixin):
    __tablename__ = "articles"
    __table_args__ = (
        UniqueConstraint("canonical_url", name="uq_articles_canonical_url"),
        UniqueConstraint("content_fingerprint", name="uq_articles_fingerprint"),
        Index("ix_articles_published_at", "published_at"),
        Index("ix_articles_importance", "importance_score"),
        Index("ix_articles_status", "processing_status"),
        Index("ix_articles_primary_category", "primary_category"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    canonical_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    headline: Mapped[str] = mapped_column(String(500), nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sources.id"))
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text)
    excerpt: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(12), default="en")
    author: Mapped[str | None] = mapped_column(String(255))
    country: Mapped[str | None] = mapped_column(String(8))
    content_type: Mapped[str] = mapped_column(String(40), default="article")
    processing_status: Mapped[str] = mapped_column(String(40), default="collected")
    ai_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    ai_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    primary_category: Mapped[str | None] = mapped_column(String(80))
    tags: Mapped[list | None] = mapped_column(JSON)
    subcategories: Mapped[list | None] = mapped_column(JSON)
    importance_score: Mapped[int | None] = mapped_column(Integer)
    event_importance: Mapped[float | None] = mapped_column(Float)
    source_credibility: Mapped[float | None] = mapped_column(Float)
    relevance_score: Mapped[float | None] = mapped_column(Float)
    corroboration_score: Mapped[float | None] = mapped_column(Float)
    recency_score: Mapped[float | None] = mapped_column(Float)
    scoring_explanation: Mapped[str | None] = mapped_column(Text)
    related_story_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("related_stories.id"))
    bookmarked: Mapped[bool] = mapped_column(Boolean, default=False)

    source: Mapped[Source | None] = relationship(back_populates="articles")
    summary: Mapped[Summary | None] = relationship(back_populates="article", uselist=False)
    entities: Mapped[list[ArticleEntity]] = relationship(back_populates="article")
    social_posts: Mapped[list[SocialPost]] = relationship(back_populates="article")
    related_story: Mapped[RelatedStory | None] = relationship(back_populates="articles")


class SocialPost(Base, TimestampMixin):
    __tablename__ = "social_posts"
    __table_args__ = (Index("ix_social_person", "person_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    article_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("articles.id"))
    person_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_post_url: Mapped[str | None] = mapped_column(String(1000))
    platform: Mapped[str | None] = mapped_column(String(80))
    original_post_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reporting_publication: Mapped[str] = mapped_column(String(255), nullable=False)
    reporting_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    topic: Mapped[str | None] = mapped_column(String(255))
    summary: Mapped[str | None] = mapped_column(Text)
    context: Mapped[str | None] = mapped_column(Text)
    statement_source: Mapped[str | None] = mapped_column(String(255))
    is_direct_quote: Mapped[bool] = mapped_column(Boolean, default=False)
    is_original_social_post: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution_note: Mapped[str] = mapped_column(
        Text,
        default="Reported by a publication. Not labelled as an original social post unless a cited URL supports it.",
    )

    article: Mapped[Article | None] = relationship(back_populates="social_posts")


class Entity(Base, TimestampMixin):
    __tablename__ = "entities"
    __table_args__ = (UniqueConstraint("normalized_name", "entity_type", name="uq_entity_name_type"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)  # person, company, topic, org
    country: Mapped[str | None] = mapped_column(String(8))

    articles: Mapped[list[ArticleEntity]] = relationship(back_populates="entity")


class ArticleEntity(Base):
    __tablename__ = "article_entities"
    __table_args__ = (UniqueConstraint("article_id", "entity_id", name="uq_article_entity"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id"), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), ForeignKey("entities.id"), nullable=False)
    salience: Mapped[float | None] = mapped_column(Float)

    article: Mapped[Article] = relationship(back_populates="entities")
    entity: Mapped[Entity] = relationship(back_populates="articles")


class Summary(Base, TimestampMixin):
    __tablename__ = "summaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id"), unique=True, nullable=False)
    short_headline: Mapped[str | None] = mapped_column(String(300))
    concise_summary: Mapped[str | None] = mapped_column(Text)
    key_facts: Mapped[list | None] = mapped_column(JSON)
    main_entities: Mapped[list | None] = mapped_column(JSON)
    important_numbers: Mapped[list | None] = mapped_column(JSON)
    relevant_dates: Mapped[list | None] = mapped_column(JSON)
    what_happened: Mapped[str | None] = mapped_column(Text)
    why_important: Mapped[str | None] = mapped_column(Text)
    who_affected: Mapped[str | None] = mapped_column(Text)
    implications: Mapped[str | None] = mapped_column(Text)
    watch_next: Mapped[str | None] = mapped_column(Text)
    facts_vs_analysis: Mapped[dict | None] = mapped_column(JSON)
    model_name: Mapped[str | None] = mapped_column(String(120))
    raw_response: Mapped[dict | None] = mapped_column(JSON)
    quality_status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
    quality_flags: Mapped[list | None] = mapped_column(JSON)

    article: Mapped[Article] = relationship(back_populates="summary")


class RelatedStory(Base, TimestampMixin):
    __tablename__ = "related_stories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    event_key: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    summary: Mapped[str | None] = mapped_column(Text)
    importance_score: Mapped[int | None] = mapped_column(Integer)

    articles: Mapped[list[Article]] = relationship(back_populates="related_story")
    links: Mapped[list[RelatedStoryArticle]] = relationship(back_populates="story")


class RelatedStoryArticle(Base):
    __tablename__ = "related_story_articles"
    __table_args__ = (UniqueConstraint("story_id", "article_id", name="uq_story_article"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    story_id: Mapped[str] = mapped_column(String(36), ForeignKey("related_stories.id"), nullable=False)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id"), nullable=False)

    story: Mapped[RelatedStory] = relationship(back_populates="links")


class DailyBriefing(Base, TimestampMixin):
    __tablename__ = "daily_briefings"
    __table_args__ = (UniqueConstraint("briefing_date", name="uq_briefing_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    briefing_date: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    intro: Mapped[str | None] = mapped_column(Text)
    sections: Mapped[list | None] = mapped_column(JSON)
    article_ids: Mapped[list | None] = mapped_column(JSON)
    model_name: Mapped[str | None] = mapped_column(String(120))


class Bookmark(Base, TimestampMixin):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("article_id", name="uq_bookmark_article"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id"), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)


class CollectionLog(Base, TimestampMixin):
    __tablename__ = "collection_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sources.id"))
    source_slug: Mapped[str | None] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    items_found: Mapped[int] = mapped_column(Integer, default=0)
    items_saved: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    source: Mapped[Source | None] = relationship(back_populates="logs")


class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    value: Mapped[dict | str | int | bool | None] = mapped_column(JSON)


class InfluentialPerson(Base, TimestampMixin):
    __tablename__ = "influential_people"
    __table_args__ = (UniqueConstraint("name", name="uq_person_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    aliases: Mapped[list | None] = mapped_column(JSON)
    roles: Mapped[list | None] = mapped_column(JSON)
    organisation: Mapped[str | None] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

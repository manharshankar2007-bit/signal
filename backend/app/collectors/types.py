from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class CollectedItem(BaseModel):
    headline: str
    url: str
    source_name: str
    source_type: str
    published_at: datetime | None = None
    excerpt: str | None = None
    raw_text: str | None = None
    author: str | None = None
    language: str = "en"
    category: str | None = None
    country: str | None = None
    content_type: str = "article"
    extra: dict = Field(default_factory=dict)


class CollectionResult(BaseModel):
    source_slug: str
    status: str
    items: list[CollectedItem] = Field(default_factory=list)
    error: str | None = None
    items_found: int = 0
    items_filtered: int = 0

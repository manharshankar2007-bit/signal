from pydantic import BaseModel, Field, field_validator


class ArticleSummaryAI(BaseModel):
    short_headline: str
    concise_summary: str
    key_facts: list[str] = Field(default_factory=list)
    main_entities: list[str] = Field(default_factory=list)
    important_numbers: list[str] = Field(default_factory=list)
    relevant_dates: list[str] = Field(default_factory=list)

    @field_validator("key_facts", "main_entities", "important_numbers", "relevant_dates")
    @classmethod
    def cap_list(cls, value: list[str]) -> list[str]:
        return [str(item)[:400] for item in value[:12]]


class ClassificationAI(BaseModel):
    tags: list[str] = Field(default_factory=list)
    subcategories: list[str] = Field(default_factory=list)
    primary_category: str
    country_focus: str | None = None


class ImportanceAI(BaseModel):
    event_importance: int = Field(ge=0, le=100)
    relevance: int = Field(ge=0, le=100)
    explanation: str


class WhyItMattersAI(BaseModel):
    what_happened: str
    why_important: str
    who_affected: str
    implications: str
    watch_next: str
    confirmed_facts: list[str] = Field(default_factory=list)
    analysis_or_speculation: list[str] = Field(default_factory=list)


class ArticleIntelligenceAI(BaseModel):
    short_headline: str
    concise_summary: str
    development_key: str
    key_facts: list[str] = Field(default_factory=list)
    main_entities: list[str] = Field(default_factory=list)
    important_numbers: list[str] = Field(default_factory=list)
    relevant_dates: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    subcategories: list[str] = Field(default_factory=list)
    primary_category: str
    country_focus: str | None = None
    event_importance: int = Field(ge=0, le=100)
    economic_impact: int = Field(ge=0, le=100)
    long_term_consequences: int = Field(ge=0, le=100)
    relevance: int = Field(ge=0, le=100)
    novelty: int = Field(ge=0, le=100)
    evidence_confidence: int = Field(ge=0, le=100)
    scoring_explanation: str
    what_happened: str
    why_important: str
    who_affected: str
    implications: str
    watch_next: str
    confirmed_facts: list[str] = Field(default_factory=list)
    analysis_or_speculation: list[str] = Field(default_factory=list)

    @field_validator(
        "key_facts",
        "main_entities",
        "important_numbers",
        "relevant_dates",
        "tags",
        "subcategories",
        "confirmed_facts",
        "analysis_or_speculation",
        mode="before",
    )
    @classmethod
    def normalize_lists(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return value


class BriefingSectionAI(BaseModel):
    category: str
    bullets: list[str]
    article_ids: list[str] = Field(default_factory=list)


class DailyBriefingAI(BaseModel):
    title: str
    intro: str
    sections: list[BriefingSectionAI]

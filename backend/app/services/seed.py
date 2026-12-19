from __future__ import annotations

import yaml
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.config.taxonomy import (
    CLASSIFICATION_TAGS,
    ENTREPRENEURSHIP_SUBCATEGORIES,
    FINANCE_SUBCATEGORIES,
    NAV_CATEGORIES,
    TECHNOLOGY_SUBCATEGORIES,
)
from app.models import Category, InfluentialPerson, Source, UserPreference


def seed_all(db: Session) -> None:
    seed_categories(db)
    seed_sources(db)
    seed_people(db)
    seed_preferences(db)
    db.commit()


def seed_categories(db: Session) -> None:
    existing_slugs = {slug for (slug,) in db.query(Category.slug).all()}

    def add_category(slug: str, name: str, parent_slug: str | None = None, description: str | None = None) -> None:
        if slug in existing_slugs:
            return
        db.add(Category(slug=slug, name=name, parent_slug=parent_slug, description=description))
        existing_slugs.add(slug)

    names = {
        "finance": "Finance & Markets",
        "entrepreneurship": "Entrepreneurship",
        "technology": "Technology & AI",
        "global_affairs": "Global Affairs",
        "social_intelligence": "Social Intelligence",
        "research": "Research & Deep Reads",
        "india": "India",
    }
    for slug in NAV_CATEGORIES:
        add_category(slug, names.get(slug, slug.replace("_", " ").title()))
    for tag in CLASSIFICATION_TAGS:
        slug = tag.lower().replace(" ", "_")
        add_category(slug, tag, description="classification tag")
    for parent, items in [
        ("finance", FINANCE_SUBCATEGORIES),
        ("entrepreneurship", ENTREPRENEURSHIP_SUBCATEGORIES),
        ("technology", TECHNOLOGY_SUBCATEGORIES),
    ]:
        for name in items:
            slug = name.lower().replace(" ", "_")
            add_category(slug, name, parent_slug=parent)


def seed_sources(db: Session) -> None:
    path = settings.sources_path
    if not path.exists():
        return
    data = yaml.safe_load(path.read_text()) or {}
    for item in data.get("sources", []):
        existing = db.query(Source).filter(Source.slug == item["slug"]).first()
        fields = {
            "name": item["name"],
            "source_type": item["source_type"],
            "category": item["category"],
            "homepage_url": item.get("homepage_url"),
            "feed_url": item.get("feed_url"),
            "list_url": item.get("list_url"),
            "country": item.get("country"),
            "language": item.get("language") or "en",
            "credibility": item.get("credibility") or 70,
            "enabled": bool(item.get("enabled")),
            "notes": item.get("notes"),
            "extra": item.get("extra") or None,
            "collection_interval_minutes": item.get("collection_interval_minutes") or settings.collect_interval_minutes,
        }
        if existing:
            # Do not overwrite user enable/disable after first seed except for metadata.
            existing.name = fields["name"]
            existing.source_type = fields["source_type"]
            existing.category = fields["category"]
            existing.homepage_url = fields["homepage_url"]
            existing.feed_url = fields["feed_url"]
            existing.list_url = fields["list_url"]
            existing.notes = fields["notes"]
            existing.credibility = fields["credibility"]
            existing.extra = fields["extra"]
            existing.collection_interval_minutes = fields["collection_interval_minutes"]
        else:
            db.add(Source(slug=item["slug"], **fields))


def seed_people(db: Session) -> None:
    path = settings.people_path
    if not path.exists():
        return
    data = yaml.safe_load(path.read_text()) or {}
    for item in data.get("people", []):
        existing = db.query(InfluentialPerson).filter(InfluentialPerson.name == item["name"]).first()
        if existing:
            existing.aliases = item.get("aliases") or []
            existing.roles = item.get("roles") or []
            existing.organisation = item.get("organisation")
        else:
            db.add(
                InfluentialPerson(
                    name=item["name"],
                    aliases=item.get("aliases") or [],
                    roles=item.get("roles") or [],
                    organisation=item.get("organisation"),
                    enabled=True,
                )
            )


def seed_preferences(db: Session) -> None:
    defaults = {
        "theme": "dark",
        "ollama_model": settings.ollama_model,
        "collect_interval_minutes": settings.collect_interval_minutes,
        "relevance_threshold": settings.relevance_threshold,
        "enabled_categories": NAV_CATEGORIES,
        "use_mock_data": False,
    }
    for key, value in defaults.items():
        if not db.query(UserPreference).filter(UserPreference.key == key).first():
            db.add(UserPreference(key=key, value=value))

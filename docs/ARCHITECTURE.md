# SIGNAL architecture

## Layers

1. **Source registry** (`config/sources.yaml`) describes collectors, credibility, and enablement. The database copies this on startup; operators can still toggle sources in the UI without editing YAML.
2. **Collectors** return a common `CollectedItem` model. RSS, HN public API, arXiv RSS, Product Hunt public RSS, regulatory RSS, and an optional public HTML listing collector are separate modules.
3. **Persistence** uses SQLAlchemy 2.0. SQLite is the local default. Alembic applies explicit schema migrations; the SQLAlchemy types and constraints are PostgreSQL-compatible.
4. **Intelligence** talks only to a local Ollama HTTP API. Summaries live in `summaries`, never overwriting original `articles` rows.
5. **API** is FastAPI + Pydantic. The Next.js app consumes JSON.
6. **Scheduler** (APScheduler) runs collection, heuristic/AI processing, and a daily briefing.

## Deduplication

Canonical URLs drop `www`, trailing slashes, and tracking parameters. A SHA-256 of the canonical URL is the content fingerprint. Unique constraints prevent duplicates under race conditions.

## Social intelligence

SIGNAL does not call the X API and does not scrape X. A watchlist of people is matched against reporting text from approved publications. A row is only marked as an original social post when the reporting text contains a cited `x.com` / `twitter.com` / LinkedIn URL.

## Scoring

Importance is a transparent 0–100 blend with configurable weights: event importance 35%, personal/category relevance 25%, source credibility 20%, and independent corroboration 20%. Recency adjusts the weighted score by up to ±7.5 points. Related-story reports provide the corroboration count. Engagement metrics are not used.

## Adding a source

Add a block to `config/sources.yaml` with a real `feed_url`, restart the backend (or POST `/api/sources`). Do not invent RSS paths. Run `python scripts/validate_sources.py` first.

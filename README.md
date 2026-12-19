# SIGNAL

Personal intelligence platform that collects public information, analyses it with a locally hosted Ollama model, and presents a daily briefing.

SIGNAL is designed to reduce information overload across finance, entrepreneurship, technology, global affairs, social intelligence, research, and India-specific developments. It prioritises quality, attribution, and credibility over volume.

## Architecture

```
frontend (Next.js :3000)
    └── /api/*  proxied to FastAPI
backend (FastAPI :8000)
    ├── collectors (RSS, HN, arXiv, Product Hunt, web, regulatory)
    ├── AI services (Ollama HTTP API)
    ├── SQLAlchemy + SQLite (Alembic migrations)
    └── APScheduler
config/sources.yaml     source registry (enable/disable without code changes)
config/people.yaml      influential people watchlist
```

**Decisions**

- SQLite for local development; models use portable types so PostgreSQL is a later swap.
- Sync SQLAlchemy for collectors + scheduler reliability; FastAPI endpoints use a session-per-request.
- All LLM calls go to local Ollama. No OpenAI or other paid inference.
- No paid X/news APIs. Social intelligence is inferred from curated publications that *report on* statements, with citations stored separately from original article text.
- Source URLs are only enabled after HTTP validation. Candidates without working public feeds stay in the registry as `enabled: false`.

## Requirements

- Python 3.11+
- Node.js 20+
- [Ollama](https://ollama.com) running locally
- A local model, for example `qwen3:4b` or `qwen2.5:14b`

## Quick start

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
# edit SIGNAL_OLLAMA_MODEL if needed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On first start, Alembic creates the database schema and sources are loaded from YAML. Then:

```bash
# optional: validate feeds and collect once
cd .. && python scripts/validate_sources.py
# via API
curl -X POST http://127.0.0.1:8000/api/collect/run
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### 3. Ollama

```bash
ollama serve
ollama pull qwen3:4b
```

Collection works without Ollama. Summaries, classification, scoring, and briefings require it.

## Stages

| Stage | Status | What it covers |
| --- | --- | --- |
| 1 | Implemented | Repo, FastAPI, Next.js, SQLite, dashboard |
| 2 | Implemented | RSS collection, validated sources, dedup |
| 3 | Implemented | Ollama summariser, classifier, importance |
| 4 | Implemented | Live UI, search, filters, bookmarks |
| 5 | Implemented | Social intelligence, HN, arXiv, briefings |
| 6 | Implemented | Scheduler, tests, docs |

## Environment

See [`.env.example`](.env.example). Never put secrets in source code. SIGNAL does not need paid API keys. The default local model is `qwen3:4b`, and all inference stays on the local Ollama server.

The backend applies checked-in Alembic migrations at startup. A database created by the earlier `create_all` version is stamped only when its tables match the complete current model set; an incomplete unversioned database stops with an error so it can be reviewed without dropping data.

## Tests

```bash
cd backend
source .venv/bin/activate
pytest
```

## Legal

Collectors respect public feeds and documented APIs. They do not bypass paywalls, logins, or CAPTCHAs. Store original URLs and credit publishers. Review each site’s terms before enabling extra sources.

## Low-cost deployment

- Deploy the `signal-api` service from `render.yaml` on Render Free. Its FastAPI scheduler collects from enabled feeds and clears the previous day's records at 00:05 Asia/Kolkata; Ollama remains disabled.
- Deploy `frontend/` on Vercel Hobby with `SIGNAL_API_URL` set to the Render service URL. The existing Next.js rewrite proxies `/signal-api/*` to FastAPI.
- The homepage polls every five minutes, which keeps Render's free service active while the page is open. Render Free sleeps after 15 minutes without inbound traffic and has an ephemeral filesystem. If the page is closed long enough, a wake/restart can clear the day's SQLite cache; the backend runs collection on startup and rebuilds the current edition.
- For durable data when the page is closed, Render requires paid persistent storage or an external database. This setup intentionally keeps only today's qualifying stories and does not depend on Ollama.

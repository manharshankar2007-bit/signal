# Running SIGNAL locally

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
uvicorn app.main:app --reload --port 8000
```

API docs: http://127.0.0.1:8000/docs

## Frontend

```bash
cd frontend
npm install
npm run dev
```

UI: http://localhost:3000

## Ollama

```bash
ollama serve
ollama pull qwen3:4b
```

Set `SIGNAL_OLLAMA_MODEL` in `.env`. Collection works if Ollama is down; analysis is heuristic-only.

## First collection

```bash
curl -X POST http://127.0.0.1:8000/api/collect/run \
  -H 'Content-Type: application/json' \
  -d '{"process_ai": true, "generate_briefing": true, "ai_limit": 6}'
```

Keep `ai_limit` small on first run; local models are slow.

## Tests

```bash
cd backend && source .venv/bin/activate && pytest
```

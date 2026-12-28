# MiniBot Clone

A support-document RAG assistant that makes support articles searchable by converting them into clean Markdown documents.

## Setup & local run

Requires **Python 3.12+**, [uv](https://docs.astral.sh/uv/), and **Node.js 24+** for the optional web demo.

```powershell
uv sync
cp .env.example .env
```

Set these values in `.env` (never commit real credentials):

```dotenv
ARTICLES_API_URL=https://support.optisigns.com/api/v2/help_center/en-us/articles.json?per_page=100
GEMINI_API_KEY=<your-gemini-api-key>
```

```powershell
uv run main                          # Scrape and sync once; calls live APIs
uv run uvicorn api:app --reload       # Start the optional chat API
```

In another terminal, run `npm --prefix web ci` then `npm --prefix web run dev`. Open **http://127.0.0.1:5173**; the UI calls `POST /ask` through Vite's proxy. API docs: **http://127.0.0.1:8000/docs**. Alternatively, preview answers with `uv run python scripts/ask.py "How do I add a YouTube video?"`. Queries are independent; previous chat messages are not sent to Gemini. See [web setup](web/README.md).

## Docker & daily job

```powershell
docker build -t minibot-job .
docker run --rm --env-file .env minibot-job
```

The container runs ingestion once, exiting **0** on success or **1** on a handled pipeline failure. GitHub Actions publishes Linux/AMD64 images to GHCR. AWS ECS Fargate runs the job via EventBridge Scheduler, configured for **00:15 daily, Asia/Saigon (UTC+7)**. The Gemini API key is injected at runtime and stays server-side. Logs go to CloudWatch.

![System architecture diagram](assets/architecture.svg)

Articles are matched by ID and SHA-256 content hash. Only new/changed articles are uploaded; unchanged uploads are skipped. Stale versions are removed after an active current version is available, with cleanup retried on subsequent runs. Logs report `added`, `updated`, `skipped`, `files_embedded`, and `chunks_estimated`.

## Chunking

Each article is uploaded as a separate document with its article ID, content hash and source URL as metadata. Gemini's whitespace chunker splits it (max 500 words per chunk, 50 overlap), so no client-side splitting is needed. Most support articles are step-by-step guides, and this size is intended to keep related steps together. Chunk counts in the logs are estimated locally from word counts.

## Evidence & tests

- [Last successful AWS job log (CSV)](artifacts/log-events-viewer-result.csv)
- [Daily schedule](artifacts/amazon-eventbridge/daily-schedule-details.png) · [ECS task / exit code](artifacts/amazon-ecs/task-overview.png) · [Job result](artifacts/amazon-ecs/job-success-logs.png)
- [Chatbot screenshot: YouTube answer with citation](artifacts/chatbot-answer.png) — captured in the custom React demo, not AI Studio.
- Run mocked uploader regression tests: `uv run python -m unittest discover -s tests -v`.

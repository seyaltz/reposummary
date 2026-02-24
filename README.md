# GitHub Repository Summarizer API

REST API that accepts a GitHub repository URL and returns a structured summary powered by an LLM.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your NEBIUS_API_KEY
```

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `NEBIUS_API_KEY` | Yes | — | Nebius AI Studio API key |
| `LLM_BASE_URL` | No | `https://api.tokenfactory.nebius.com/v1/` | OpenAI-compatible API base URL |
| `LLM_MODEL` | No | `deepseek-ai/DeepSeek-V3.2` | Model identifier |
| `GITHUB_TOKEN` | No | — | GitHub PAT (raises rate limits from 60 to 5000 req/hr) |

## Running

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API

### POST /summarize

**Request:**
```json
{"github_url": "https://github.com/psf/requests"}
```

**Response:**
```json
{
  "summary": "...",
  "technologies": ["Python", "..."],
  "structure": "..."
}
```

## Tests

```bash
pytest tests/
```

## How It Works

`POST /summarize` with `{"github_url": "..."}` triggers a multi-step pipeline:

1. **URL validation** — regex extracts owner/repo, Pydantic rejects invalid GitHub URLs (422)
2. **Fetch repo tree** — single call to GitHub's recursive tree API for all file paths and sizes
3. **Fetch repo metadata** — GitHub API provides description, topics, languages, stars, license, homepage (best-effort, won't fail the request)
4. **LLM file selection (phase 1)** — sends folder hierarchy + file paths to LLM, which picks ~20 most relevant files. Falls back to README + config files if the LLM call fails
5. **Download file contents** — fetches raw content for selected files, truncates at 20k chars each
6. **LLM summarization (phase 2)** — sends metadata + tree + file contents to LLM, requesting structured JSON with summary, technologies, and structure
7. **Post-processing** — deduplicates technologies list, returns response

## Design Decisions

- **Two-phase LLM approach**: Phase 1 selects files intelligently (LLM understands which files matter), Phase 2 summarizes with full context. This handles large repos where you can't send everything.
- **GitHub metadata enrichment**: Free API calls for description, languages, topics, stars give the LLM strong signals without spending tokens on file contents.
- **Graceful degradation**: Metadata fetch and file selection are best-effort. If either fails, the pipeline continues with fallbacks.
- **Technology deduplication**: LLMs sometimes repeat entries — post-processing removes duplicates case-insensitively.

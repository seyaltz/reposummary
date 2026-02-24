# CLAUDE.md

## Project
GitHub Repository Summarizer API — Nebius AI Performance Engineering 2026 admission assignment.

## Stack
- Python 3.11+, FastAPI, httpx, openai SDK
- LLM: Nebius AI Studio (DeepSeek-V3.2 via OpenAI-compatible API)

## Commands
- Run server: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
- Run tests: `pytest tests/`
- Test API key: `python test_key.py`
- Install deps: `pip install -r requirements.txt`

## Architecture
- `app/main.py` — FastAPI app, POST /summarize endpoint, orchestrates the pipeline
- `app/github_client.py` — GitHub API: repo tree, metadata (description/languages/topics/stars), raw file content
- `app/file_filter.py` — Folder hierarchy builder, path normalization, fallback file selection
- `app/prompt.py` — System prompts and user prompt construction for both LLM phases
- `app/llm_client.py` — Two LLM calls: file selection (phase 1) and summarization (phase 2)
- `test_key.py` — Standalone script to verify Nebius API key

## Key Decisions
- Two-phase LLM: phase 1 picks ~20 relevant files from tree, phase 2 summarizes with file contents + metadata
- GitHub metadata (description, languages, topics, stars, homepage) enriches the LLM prompt for free
- Fallback to README + config files if LLM file selection fails
- Technology deduplication in post-processing to handle LLM repetition

# GitHub Repository Summarizer API

REST API that accepts a GitHub repository URL and returns a structured summary powered by an LLM.

## Setup and Run Instructions

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your Nebius API key
export NEBIUS_API_KEY="your-key-here"

# 3. (Optional) Set a GitHub token to avoid rate limits
export GITHUB_TOKEN="your-github-pat"

# 4. Start the server
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 5. Test it
curl -X POST http://localhost:8000/summarize \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/psf/requests"}'
```

## Model Choice

**DeepSeek-V3.2** via Nebius Token Factory. It handles large context windows well (needed for file trees and source code), follows structured JSON output instructions reliably, and is cost-effective on the Nebius platform.

## Repository Content Handling

The service uses a **two-phase LLM approach** to handle repository contents:

**Phase 1 — Intelligent file selection:** The full file tree (paths only, no content) and a folder hierarchy are sent to the LLM, which picks the ~20 most relevant files for understanding the project. This is better than rule-based heuristics because the LLM understands which files matter in context (e.g., it knows `src/SearchEngine.java` is more informative than `src/Utils.java`). If this call fails, it falls back to README + config files.

**Phase 2 — Summarization with context:** The selected file contents (truncated at 20k chars each), the full file tree, and GitHub API metadata (description, topics, language breakdown, stars, homepage) are sent to the LLM to produce the final summary.

**What gets included:**
- README files (highest signal for project purpose)
- Config files (package.json, Cargo.toml, pyproject.toml — reveal tech stack)
- Key source files (chosen by the LLM based on the tree structure)
- GitHub metadata (description, topics, languages, stars — free context from the API)

**What gets skipped:**
- Binary files (images, executables, compiled artifacts)
- Lock files (package-lock.json, yarn.lock, poetry.lock)
- Generated/vendor directories (node_modules, __pycache__, dist, build, .git)
- Files over 500KB (likely generated or binary)
- Individual files truncated at 20k chars, max 20 files total

**Why this approach:** Repositories can have thousands of files but the LLM context window is finite. Rather than using only static heuristics, letting the LLM choose which files to read means it can adapt to any project structure — a Rust workspace, a monorepo, a single-file script — without hardcoded rules.

## API

### POST /summarize

**Request:**
```json
{"github_url": "https://github.com/psf/requests"}
```

**Success Response:**
```json
{
  "summary": "...",
  "technologies": ["Python", "..."],
  "structure": "..."
}
```

**Error Response:**
```json
{"status": "error", "message": "Error description"}
```

## Tests

```bash
pytest tests/
```

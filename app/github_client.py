import os
import re

import httpx

GITHUB_API = "https://api.github.com"
RAW_GITHUB_BASE = "https://raw.githubusercontent.com"
HTTP_TIMEOUT_SECONDS = 30
GITHUB_REPO_URL_RE = re.compile(
    r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$"
)


def parse_github_url(url: str) -> tuple[str, str]:
    """Extract owner and repo from a GitHub URL. Raises ValueError if invalid."""
    m = GITHUB_REPO_URL_RE.match(url)
    if not m:
        raise ValueError(f"Invalid GitHub repository URL: {url}")
    return m.group(1), m.group(2)


def _headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def fetch_repo_tree(owner: str, repo: str) -> list[dict]:
    """Fetch the full file tree (recursive) for the default branch."""
    url = f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
        resp = await client.get(url, headers=_headers())
        resp.raise_for_status()
        data = resp.json()
    return [
        {"path": item["path"], "size": item.get("size", 0), "type": item["type"]}
        for item in data.get("tree", [])
        if item["type"] == "blob"
    ]


async def fetch_repo_metadata(owner: str, repo: str) -> dict:
    """Fetch repo metadata: description, languages, and topics."""
    headers = _headers()
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
        # Repo info (description, default branch, stars, etc.)
        repo_resp = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}", headers=headers
        )
        repo_resp.raise_for_status()
        repo_data = repo_resp.json()

        # Language breakdown (bytes per language)
        lang_resp = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/languages", headers=headers
        )
        lang_resp.raise_for_status()
        languages = lang_resp.json()  # e.g. {"Python": 120000, "Shell": 500}

    return {
        "description": repo_data.get("description") or "",
        "topics": repo_data.get("topics", []),
        "primary_language": repo_data.get("language") or "",
        "default_branch": repo_data.get("default_branch", "main"),
        "homepage": repo_data.get("homepage") or "",
        "stars": repo_data.get("stargazers_count", 0),
        "forks": repo_data.get("forks_count", 0),
        "open_issues": repo_data.get("open_issues_count", 0),
        "license": (repo_data.get("license") or {}).get("spdx_id", ""),
        "created_at": repo_data.get("created_at") or "",
        "updated_at": repo_data.get("updated_at") or "",
        "languages": languages,
    }


async def fetch_file_content(owner: str, repo: str, path: str) -> str:
    """Download a single file's raw content."""
    url = f"{RAW_GITHUB_BASE}/{owner}/{repo}/HEAD/{path}"
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
        resp = await client.get(url, headers=_headers())
        resp.raise_for_status()
        return resp.text

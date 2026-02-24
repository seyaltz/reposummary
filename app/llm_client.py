import json
import os

from openai import AsyncOpenAI

from .file_filter import MAX_SELECTED_FILES, normalize_selected_paths
from .prompt import (
    FILE_SELECTION_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_file_selection_prompt,
    build_user_prompt,
)

DEFAULT_BASE_URL = "https://api.tokenfactory.nebius.com/v1/"
DEFAULT_MODEL = "deepseek-ai/DeepSeek-V3.2"


def _api_key() -> str:
    api_key = os.getenv("NEBIUS_API_KEY")
    if not api_key:
        raise ValueError("NEBIUS_API_KEY environment variable is not set")
    return api_key


def _client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=_api_key(),
        base_url=os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL),
    )


def _strip_code_fences(text: str) -> str:
    if not text.startswith("```"):
        return text
    cleaned = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    return cleaned.strip()


def _dedup_technologies(technologies: list) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for t in technologies:
        key = t.lower().strip()
        if key not in seen:
            seen.add(key)
            deduped.append(t)
    return deduped


def _parse_relevant_files(text: str) -> list[str]:
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Selector response must be a JSON object")
    relevant_files = payload.get("relevant_files", [])
    if not isinstance(relevant_files, list):
        raise ValueError("'relevant_files' must be a list")
    return [p for p in relevant_files if isinstance(p, str)]


async def summarize_repo(
    owner: str,
    repo: str,
    tree_paths: list[str],
    file_contents: dict[str, str],
    metadata: dict | None = None,
) -> dict:
    """Call the LLM and return parsed JSON summary."""
    client = _client()
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)
    user_prompt = build_user_prompt(owner, repo, tree_paths, file_contents, metadata)

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=1024,
    )

    text = _strip_code_fences((response.choices[0].message.content or "").strip())
    result = json.loads(text)

    if "technologies" in result and isinstance(result["technologies"], list):
        result["technologies"] = _dedup_technologies(result["technologies"])

    return result


async def select_relevant_files(
    owner: str,
    repo: str,
    tree_paths: list[str],
    folder_hierarchy: str,
) -> list[str]:
    """Ask the LLM to pick the most relevant files from the repo tree."""
    client = _client()
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": FILE_SELECTION_SYSTEM_PROMPT},
            {"role": "user", "content": build_file_selection_prompt(
                owner, repo, folder_hierarchy, tree_paths,
            )},
        ],
        temperature=0,
        max_tokens=512,
    )

    text = _strip_code_fences((response.choices[0].message.content or "").strip())
    return normalize_selected_paths(
        _parse_relevant_files(text), tree_paths, MAX_SELECTED_FILES,
    )

import json
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from openai import AuthenticationError
from pydantic import BaseModel, field_validator

from .file_filter import (
    MAX_SELECTED_FILES,
    build_folder_hierarchy,
    fallback_selected_paths,
    normalize_selected_paths,
    truncate_content,
)
from .github_client import (
    fetch_file_content,
    fetch_repo_metadata,
    fetch_repo_tree,
    parse_github_url,
)
from .llm_client import select_relevant_files, summarize_repo

load_dotenv()

app = FastAPI(title="GitHub Repo Summarizer")


def _error_response(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"status": "error", "message": message},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return _error_response(422, f"Invalid request: {exc.errors()[0]['msg']}")


class SummarizeRequest(BaseModel):
    github_url: str

    @field_validator("github_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        parse_github_url(v)
        return v


class SummarizeResponse(BaseModel):
    summary: str
    technologies: list[str]
    structure: str


async def _download_selected_files(
    owner: str,
    repo: str,
    selected: list[dict[str, Any]],
) -> dict[str, str]:
    file_contents: dict[str, str] = {}
    for item in selected:
        try:
            content = await fetch_file_content(owner, repo, item["path"])
            file_contents[item["path"]] = truncate_content(content)
        except Exception:
            continue
    return file_contents


async def _select_files_for_ingestion(
    owner: str,
    repo: str,
    tree: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    tree_paths = [f["path"] for f in tree]
    hierarchy = build_folder_hierarchy(tree_paths)

    try:
        selected_paths = await select_relevant_files(owner, repo, tree_paths, hierarchy)
    except Exception:
        selected_paths = []

    selected_paths = normalize_selected_paths(
        selected_paths, tree_paths, max_files=MAX_SELECTED_FILES,
    )
    if not selected_paths:
        selected_paths = fallback_selected_paths(tree, max_files=MAX_SELECTED_FILES)

    path_to_item = {item["path"]: item for item in tree}
    selected_items = [path_to_item[p] for p in selected_paths if p in path_to_item]
    return selected_items, tree_paths


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize(req: SummarizeRequest):
    owner, repo = parse_github_url(req.github_url)

    try:
        tree = await fetch_repo_tree(owner, repo)
    except Exception as e:
        return _error_response(502, f"Failed to fetch repository: {e}")

    if not tree:
        return _error_response(404, "Repository is empty or not found")

    metadata = None
    try:
        metadata = await fetch_repo_metadata(owner, repo)
    except Exception:
        pass

    selected, tree_paths = await _select_files_for_ingestion(owner, repo, tree)
    file_contents = await _download_selected_files(owner, repo, selected)

    try:
        result = await summarize_repo(owner, repo, tree_paths, file_contents, metadata)
    except json.JSONDecodeError:
        return _error_response(502, "LLM returned invalid JSON")
    except ValueError as e:
        return _error_response(500, str(e))
    except AuthenticationError:
        return _error_response(401, "NEBIUS_API_KEY is invalid")
    except Exception as e:
        return _error_response(502, f"LLM request failed: {e}")

    return SummarizeResponse(**result)

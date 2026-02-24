import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

MOCK_METADATA = {
    "description": "A test repo",
    "topics": ["python"],
    "primary_language": "Python",
    "default_branch": "main",
    "homepage": "",
    "stars": 10,
    "forks": 2,
    "open_issues": 0,
    "license": "MIT",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-06-01T00:00:00Z",
    "languages": {"Python": 5000},
}

MOCK_TREE = [
    {"path": "README.md", "size": 100, "type": "blob"},
    {"path": "main.py", "size": 200, "type": "blob"},
]

MOCK_LLM_RESULT = {
    "summary": "A test project.",
    "technologies": ["Python"],
    "structure": "Flat layout with a single module.",
}


def test_invalid_url_rejected():
    resp = client.post("/summarize", json={"github_url": "https://example.com/foo"})
    assert resp.status_code == 422
    data = resp.json()
    assert data["status"] == "error"
    assert "message" in data


def test_invalid_url_no_repo():
    resp = client.post("/summarize", json={"github_url": "https://github.com/owner"})
    assert resp.status_code == 422
    data = resp.json()
    assert data["status"] == "error"


def test_missing_body():
    resp = client.post("/summarize", json={})
    assert resp.status_code == 422
    data = resp.json()
    assert data["status"] == "error"


@patch("app.main.fetch_repo_metadata", new_callable=AsyncMock, return_value=MOCK_METADATA)
@patch("app.main.fetch_repo_tree", new_callable=AsyncMock, return_value=MOCK_TREE)
@patch("app.main.fetch_file_content", new_callable=AsyncMock, return_value="# Hello")
@patch("app.main.select_relevant_files", new_callable=AsyncMock, return_value=["README.md"])
@patch("app.main.summarize_repo", new_callable=AsyncMock, return_value=MOCK_LLM_RESULT)
def test_summarize_success(mock_llm, mock_selector, mock_file, mock_tree, mock_meta):
    resp = client.post(
        "/summarize", json={"github_url": "https://github.com/owner/repo"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["summary"] == "A test project."
    assert "Python" in data["technologies"]
    assert "structure" in data


@patch("app.main.fetch_repo_tree", new_callable=AsyncMock, side_effect=Exception("network"))
def test_github_fetch_failure(mock_tree):
    resp = client.post(
        "/summarize", json={"github_url": "https://github.com/owner/repo"}
    )
    assert resp.status_code == 502
    data = resp.json()
    assert data["status"] == "error"
    assert "network" in data["message"]


@patch("app.main.fetch_repo_tree", new_callable=AsyncMock, return_value=[])
def test_empty_repo(mock_tree):
    resp = client.post(
        "/summarize", json={"github_url": "https://github.com/owner/repo"}
    )
    assert resp.status_code == 404
    data = resp.json()
    assert data["status"] == "error"


@patch("app.main.fetch_repo_metadata", new_callable=AsyncMock, return_value=MOCK_METADATA)
@patch("app.main.fetch_repo_tree", new_callable=AsyncMock, return_value=[
    {"path": "README.md", "size": 100, "type": "blob"},
    {"path": "app/main.py", "size": 200, "type": "blob"},
])
@patch("app.main.fetch_file_content", new_callable=AsyncMock, return_value="# Hello")
@patch("app.main.select_relevant_files", new_callable=AsyncMock, return_value=["does/not/exist.py", "README.md"])
@patch("app.main.summarize_repo", new_callable=AsyncMock, return_value=MOCK_LLM_RESULT)
def test_selector_unknown_paths_are_filtered(mock_llm, mock_selector, mock_file, mock_tree, mock_meta):
    resp = client.post(
        "/summarize", json={"github_url": "https://github.com/owner/repo"}
    )
    assert resp.status_code == 200
    assert mock_file.await_count == 1
    mock_file.assert_awaited_once_with("owner", "repo", "README.md")


@patch("app.main.fetch_repo_metadata", new_callable=AsyncMock, return_value=MOCK_METADATA)
@patch("app.main.fetch_repo_tree", new_callable=AsyncMock, return_value=[
    {"path": f"src/file_{i}.py", "size": 10, "type": "blob"} for i in range(30)
])
@patch("app.main.fetch_file_content", new_callable=AsyncMock, return_value="# Hello")
@patch("app.main.select_relevant_files", new_callable=AsyncMock, return_value=[
    f"src/file_{i}.py" for i in range(30)
])
@patch("app.main.summarize_repo", new_callable=AsyncMock, return_value=MOCK_LLM_RESULT)
def test_selector_result_is_capped_to_twenty(mock_llm, mock_selector, mock_file, mock_tree, mock_meta):
    resp = client.post(
        "/summarize", json={"github_url": "https://github.com/owner/repo"}
    )
    assert resp.status_code == 200
    assert mock_file.await_count == 20


@patch("app.main.fetch_repo_metadata", new_callable=AsyncMock, return_value=MOCK_METADATA)
@patch("app.main.fetch_repo_tree", new_callable=AsyncMock, return_value=[
    {"path": "README.md", "size": 100, "type": "blob"},
    {"path": "pyproject.toml", "size": 100, "type": "blob"},
    {"path": "src/app.py", "size": 100, "type": "blob"},
])
@patch("app.main.fetch_file_content", new_callable=AsyncMock, return_value="# Hello")
@patch("app.main.select_relevant_files", new_callable=AsyncMock, side_effect=json.JSONDecodeError("bad json", "doc", 0))
@patch("app.main.summarize_repo", new_callable=AsyncMock, return_value=MOCK_LLM_RESULT)
def test_selector_invalid_json_falls_back_to_default(mock_llm, mock_selector, mock_file, mock_tree, mock_meta):
    resp = client.post(
        "/summarize", json={"github_url": "https://github.com/owner/repo"}
    )
    assert resp.status_code == 200
    assert mock_file.await_count == 2

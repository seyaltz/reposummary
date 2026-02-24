import os

TIER_CONFIG = 1

MAX_FILE_CHARS = 20_000
MAX_SELECTED_FILES = 20

CONFIG_NAMES = {
    "pyproject.toml", "setup.py", "setup.cfg", "package.json", "Cargo.toml",
    "go.mod", "Makefile", "CMakeLists.txt", "Dockerfile", "docker-compose.yml",
    "docker-compose.yaml", ".github/workflows", "Gemfile", "build.gradle",
    "pom.xml", "tsconfig.json", "webpack.config.js", "vite.config.ts",
    "vite.config.js",
}


def _tier(path: str) -> int:
    name = os.path.basename(path).lower()
    if name.startswith("readme"):
        return 0  # TIER_README
    if os.path.basename(path) in CONFIG_NAMES or path in CONFIG_NAMES:
        return TIER_CONFIG
    return 4  # TIER_OTHER


def truncate_content(content: str, max_chars: int = MAX_FILE_CHARS) -> str:
    if len(content) <= max_chars:
        return content
    return content[:max_chars] + "\n... [truncated]"


def build_folder_hierarchy(paths: list[str]) -> str:
    tree: dict = {}
    for path in sorted(paths):
        parts = path.split("/")
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node.setdefault("__files__", []).append(parts[-1])

    lines: list[str] = []

    def _render(node: dict, depth: int) -> None:
        indent = "  " * depth
        for dirname in sorted(k for k in node.keys() if k != "__files__"):
            lines.append(f"{indent}{dirname}/")
            _render(node[dirname], depth + 1)
        for filename in sorted(node.get("__files__", [])):
            lines.append(f"{indent}{filename}")

    _render(tree, 0)
    return "\n".join(lines)


def normalize_selected_paths(
    selected_paths: list[str],
    valid_paths: list[str],
    max_files: int = MAX_SELECTED_FILES,
) -> list[str]:
    valid_path_set = set(valid_paths)
    normalized: list[str] = []
    seen: set[str] = set()
    for path in selected_paths:
        if path in seen or path not in valid_path_set:
            continue
        seen.add(path)
        normalized.append(path)
        if len(normalized) >= max_files:
            break
    return normalized


def fallback_selected_paths(
    tree: list[dict],
    max_files: int = MAX_SELECTED_FILES,
) -> list[str]:
    paths = [item["path"] for item in tree if item.get("type") == "blob"]
    if not paths:
        return []

    readmes = [p for p in paths if os.path.basename(p).lower().startswith("readme")]
    configs = [p for p in paths if _tier(p) == TIER_CONFIG]

    fallback: list[str] = []
    if readmes:
        fallback.append(sorted(readmes)[0])
    if configs:
        primary_config = sorted(configs)[0]
        if primary_config not in fallback:
            fallback.append(primary_config)

    if not fallback:
        fallback.append(sorted(paths)[0])

    return fallback[:max_files]

SYSTEM_PROMPT = """\
You are a code repository analyst. Given a repository's GitHub metadata, file tree, \
and selected file contents, produce a structured JSON summary.

Respond with ONLY valid JSON matching this schema:
{
  "summary": "...",
  "technologies": ["...", "..."],
  "structure": "..."
}

Field requirements:

summary (2-4 sentences):
- State WHAT the project does concretely (not "this is a repository").
- Mention the problem it solves or its primary use case.
- Mention key capabilities or features that distinguish it.
- Use the GitHub metadata (description, topics, language breakdown) as strong signals.

technologies (array of strings):
- List programming languages with their role (e.g. "HCL/Terraform" not just "HCL").
- Include frameworks, infrastructure tools, and runtime platforms (Kubernetes, Slurm, Docker, etc.).
- Include build tools, CI systems, and notable libraries evident from config files.
- Order by prominence: primary language first, then frameworks, then tools.

structure (1-3 sentences):
- Describe how top-level directories are organized and what each major one contains.
- Note patterns: is each directory a standalone module? Is there shared code?
- Mention where key entrypoints, configs, or docs live.
"""

FILE_SELECTION_SYSTEM_PROMPT = """\
You are a repository file selector.
Given only a repository hierarchy and file paths, choose files most relevant for understanding the project.

Respond with ONLY valid JSON matching this schema:
{
  "relevant_files": ["path/to/file1", "path/to/file2"]
}

Rules:
- Return at most 20 paths.
- Prefer files that explain project purpose, setup, architecture, and core behavior.
- Do not invent paths. Use only paths from the provided list.
- Keep original path spelling and separators.
"""


def _format_metadata(metadata: dict) -> str:
    lines = []
    if metadata.get("description"):
        lines.append(f"- Description: {metadata['description']}")
    if metadata.get("homepage"):
        lines.append(f"- Homepage: {metadata['homepage']}")
    if metadata.get("topics"):
        lines.append(f"- Topics: {', '.join(metadata['topics'])}")
    if metadata.get("primary_language"):
        lines.append(f"- Primary language: {metadata['primary_language']}")
    if metadata.get("languages"):
        langs = metadata["languages"]
        total = sum(langs.values()) or 1
        breakdown = ", ".join(
            f"{lang} ({bytes_ * 100 // total}%)"
            for lang, bytes_ in sorted(langs.items(), key=lambda x: -x[1])
        )
        lines.append(f"- Languages: {breakdown}")
    if metadata.get("license"):
        lines.append(f"- License: {metadata['license']}")
    if metadata.get("stars"):
        lines.append(f"- Stars: {metadata['stars']:,}")
    if metadata.get("forks"):
        lines.append(f"- Forks: {metadata['forks']:,}")
    if metadata.get("open_issues"):
        lines.append(f"- Open issues: {metadata['open_issues']:,}")
    if metadata.get("created_at"):
        lines.append(f"- Created: {metadata['created_at'][:10]}")
    if metadata.get("updated_at"):
        lines.append(f"- Last updated: {metadata['updated_at'][:10]}")
    return "\n".join(lines)


def build_user_prompt(
    owner: str,
    repo: str,
    tree_paths: list[str],
    file_contents: dict[str, str],
    metadata: dict | None = None,
) -> str:
    parts = [f"# Repository: {owner}/{repo}\n"]

    if metadata:
        parts.append("## GitHub Metadata")
        parts.append(_format_metadata(metadata))
        parts.append("")

    parts.append("## File tree\n```")
    for p in tree_paths:
        parts.append(p)
    parts.append("```\n")

    parts.append("## Selected file contents\n")
    for path, content in file_contents.items():
        parts.append(f"### {path}\n```\n{content}\n```\n")

    return "\n".join(parts)


def build_file_selection_prompt(
    owner: str,
    repo: str,
    folder_hierarchy: str,
    tree_paths: list[str],
) -> str:
    parts = [f"# Repository: {owner}/{repo}\n"]

    parts.append("## Folder hierarchy\n```")
    parts.append(folder_hierarchy or "(empty)")
    parts.append("```\n")

    parts.append("## Full file path list\n```")
    for path in tree_paths:
        parts.append(path)
    parts.append("```\n")

    parts.append(
        'Return only JSON in format: {"relevant_files": ["path1", "path2"]}'
    )

    return "\n".join(parts)

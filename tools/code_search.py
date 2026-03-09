"""
Tasty — Code search tool.

Searches codebases for patterns, function definitions, and structural information.
"""

from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path

logger = logging.getLogger("tasty.tools.code_search")


def grep_search(
    pattern: str,
    root: str | Path = ".",
    file_glob: str = "*",
    max_results: int = 50,
) -> list[dict[str, str]]:
    """Search for a pattern across files using ripgrep or fallback to Python.

    Returns list of {file, line_number, content} dicts.
    """
    root_path = Path(root)

    # Try ripgrep first (fast)
    try:
        result = subprocess.run(
            ["rg", "--json", "-m", str(max_results), "-g", file_glob, pattern, str(root_path)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return _parse_rg_output(result.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # Fallback to Python regex search
    return _python_search(pattern, root_path, file_glob, max_results)


def _parse_rg_output(output: str) -> list[dict[str, str]]:
    """Parse ripgrep JSON output."""
    import json

    results = []
    for line in output.strip().split("\n"):
        if not line:
            continue
        try:
            data = json.loads(line)
            if data.get("type") == "match":
                match_data = data["data"]
                results.append({
                    "file": match_data["path"]["text"],
                    "line_number": str(match_data["line_number"]),
                    "content": match_data["lines"]["text"].strip(),
                })
        except (json.JSONDecodeError, KeyError):
            continue
    return results


def _python_search(
    pattern: str,
    root: Path,
    file_glob: str,
    max_results: int,
) -> list[dict[str, str]]:
    """Fallback search using Python regex."""
    results = []
    skip_dirs = {
        ".git", "node_modules", "__pycache__", ".venv", "venv",
        "target", "dist", "build", ".next",
    }

    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error:
        regex = re.compile(re.escape(pattern), re.IGNORECASE)

    for path in root.rglob(file_glob if file_glob != "*" else "*"):
        if any(skip in path.parts for skip in skip_dirs):
            continue
        if not path.is_file():
            continue
        if path.stat().st_size > 1_000_000:  # Skip files > 1MB
            continue

        try:
            content = path.read_text(encoding="utf-8", errors="replace")
            for i, line in enumerate(content.split("\n"), 1):
                if regex.search(line):
                    results.append({
                        "file": str(path),
                        "line_number": str(i),
                        "content": line.strip(),
                    })
                    if len(results) >= max_results:
                        return results
        except Exception:
            continue

    return results


def find_definitions(
    root: str | Path = ".",
    language: str | None = None,
) -> list[dict[str, str]]:
    """Find function/class/type definitions in a codebase.

    Useful for building a high-level map of a project's structure.
    """
    patterns = {
        "python": r"^(class |def |async def )\w+",
        "javascript": r"^(export )?(function |class |const \w+ = |let \w+ = )",
        "typescript": r"^(export )?(function |class |interface |type |const \w+ = |enum )",
        "rust": r"^(pub )?(fn |struct |enum |trait |impl |type |mod )",
        "go": r"^(func |type |var |const )",
    }

    if language and language in patterns:
        search_patterns = {language: patterns[language]}
    else:
        search_patterns = patterns

    all_defs = []
    for lang, pattern in search_patterns.items():
        results = grep_search(pattern, root, max_results=100)
        for r in results:
            r["language"] = lang
        all_defs.extend(results)

    return all_defs

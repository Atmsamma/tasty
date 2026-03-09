"""
Tasty — File reader tool.

Reads files and directories to provide source material for the discovery phase.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger("tasty.tools.file_reader")


def read_file(path: str | Path, max_chars: int = 10000) -> str:
    """Read a file and return its content, truncating if necessary."""
    p = Path(path)
    if not p.exists():
        return f"[File not found: {path}]"
    if not p.is_file():
        return f"[Not a file: {path}]"

    try:
        content = p.read_text(encoding="utf-8", errors="replace")
        if len(content) > max_chars:
            return content[:max_chars] + f"\n\n[truncated at {max_chars} chars]"
        return content
    except Exception as e:
        return f"[Error reading {path}: {e}]"


def list_directory(path: str | Path, max_depth: int = 2) -> str:
    """List directory contents recursively up to max_depth."""
    p = Path(path)
    if not p.exists():
        return f"[Directory not found: {path}]"
    if not p.is_dir():
        return f"[Not a directory: {path}]"

    lines = []
    _walk(p, lines, prefix="", depth=0, max_depth=max_depth)
    return "\n".join(lines)


def _walk(path: Path, lines: list[str], prefix: str, depth: int, max_depth: int):
    """Recursively walk a directory tree."""
    if depth > max_depth:
        return

    try:
        entries = sorted(path.iterdir(), key=lambda e: (not e.is_dir(), e.name))
    except PermissionError:
        lines.append(f"{prefix}[permission denied]")
        return

    # Skip common non-useful directories
    skip_dirs = {
        ".git", "node_modules", "__pycache__", ".venv", "venv",
        ".tox", ".mypy_cache", ".pytest_cache", "dist", "build",
        ".next", ".nuxt", "target",
    }

    for entry in entries[:100]:  # Cap to prevent massive listings
        if entry.name.startswith(".") and entry.name in skip_dirs:
            continue
        if entry.is_dir() and entry.name in skip_dirs:
            continue

        if entry.is_dir():
            lines.append(f"{prefix}{entry.name}/")
            _walk(entry, lines, prefix=prefix + "  ", depth=depth + 1, max_depth=max_depth)
        else:
            size = entry.stat().st_size
            lines.append(f"{prefix}{entry.name} ({_human_size(size)})")


def _human_size(size: int) -> str:
    """Format file size for display."""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def find_interesting_files(root: str | Path, max_files: int = 20) -> list[Path]:
    """Find files that are likely interesting for knowledge extraction.

    Prioritizes README, docs, config files, and source code entry points.
    """
    root_path = Path(root)
    if not root_path.exists():
        return []

    priority_names = {
        "README.md", "readme.md", "README", "README.rst",
        "ARCHITECTURE.md", "CONTRIBUTING.md", "CHANGELOG.md",
        "package.json", "Cargo.toml", "pyproject.toml", "setup.py",
        "go.mod", "pom.xml", "build.gradle",
        "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
        "Makefile", ".env.example",
    }

    interesting_extensions = {
        ".md", ".txt", ".rst", ".toml", ".yaml", ".yml", ".json",
    }

    found: list[Path] = []

    # First pass: priority files
    for name in priority_names:
        candidate = root_path / name
        if candidate.exists():
            found.append(candidate)

    # Second pass: docs directory
    docs_dir = root_path / "docs"
    if docs_dir.is_dir():
        for f in sorted(docs_dir.rglob("*.md"))[:10]:
            if f not in found:
                found.append(f)

    # Third pass: other interesting files
    if len(found) < max_files:
        for f in sorted(root_path.iterdir()):
            if f.is_file() and f.suffix in interesting_extensions and f not in found:
                found.append(f)
                if len(found) >= max_files:
                    break

    return found[:max_files]

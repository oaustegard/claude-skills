"""
Expand search match lines into full structural context (functions/classes).

Uses tree-sitting's AST cache for symbol boundaries. Scans the repo once
on first expand call (~700ms), then all expansions are sub-millisecond.
Falls back to a fixed-size context window if tree-sitting is unavailable.
"""

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CodeContext:
    """A structural code unit containing a match."""
    file_path: str
    start_line: int
    end_line: int
    match_line: int
    node_type: str  # "function", "class", "method"
    name: str
    source: str
    language: str | None = None
    signature: str | None = None


def find_skill(name: str) -> Path | None:
    """Folder of the installed skill `name`: next to this skill, then plugin installs, then side-load mounts."""
    here = Path(__file__).resolve().parent
    while here != here.parent and not (here / "SKILL.md").is_file():
        here = here.parent
    home = Path.home() / ".claude"
    plugin = [*home.glob(f"plugins/*/*/*/skills/{name}"), *home.glob(f"plugins/*/*/*/*/skills/{name}")]
    plugin.sort(key=lambda d: (d / "SKILL.md").stat().st_mtime if (d / "SKILL.md").is_file() else 0, reverse=True)
    for d in [here.parent / name, *plugin, *sorted(Path("/mnt/skills").glob(f"*/{name}"))]:
        if (d / "SKILL.md").is_file():
            return d
    return None


# Lazily initialized tree-sitting cache
_cache = None
_cache_root = None


def _ensure_cache(search_root: str):
    """Scan the repo with tree-sitting on first call. No-op on subsequent calls."""
    global _cache, _cache_root
    if _cache is not None and _cache_root == search_root:
        return _cache

    try:
        ts_skill = find_skill("tree-sitting")
        if ts_skill is None:
            raise ImportError("tree-sitting skill not found; it ships in the code-intelligence plugin")
        ts_scripts = str(ts_skill / "scripts")
        if ts_scripts not in sys.path:
            sys.path.insert(0, ts_scripts)
        from engine import CodeCache

        _cache = CodeCache()
        _cache.scan(search_root)
        _cache_root = search_root
        return _cache
    except Exception as e:
        print(f"tree-sitting unavailable ({e}), using window fallback",
              file=sys.stderr)
        return None


def expand_match(file_path: str, line_number: int, search_root: str,
                 signatures_only: bool = True) -> CodeContext | None:
    """
    Expand a match at file:line into its containing function/class.

    Uses tree-sitting AST data for structural boundaries. Falls back to
    a context window around the match if tree-sitting is unavailable.

    Args:
        file_path: Absolute path to matched file
        line_number: 1-indexed line number of the match
        search_root: Root directory of the codebase
        signatures_only: Return only signature, not full body
    """
    cache = _ensure_cache(search_root)
    if cache is not None:
        return _expand_from_ast(file_path, line_number, search_root,
                                cache, signatures_only)
    return _expand_window(file_path, line_number)


def _expand_from_ast(file_path: str, line_number: int, search_root: str,
                     cache, signatures_only: bool) -> CodeContext | None:
    """Expand using tree-sitting's parsed AST symbols."""
    relpath = os.path.relpath(file_path, search_root)

    # Get symbols for this file from the cache
    entry = cache.files.get(relpath)
    if not entry or not entry.symbols:
        return _expand_window(file_path, line_number)

    # Find the innermost symbol containing this line
    containing = None
    for sym in entry.symbols:
        if sym.line <= line_number <= sym.end_line:
            # Prefer the most specific (innermost) match
            if containing is None:
                containing = sym
            else:
                if sym.line >= containing.line:
                    containing = sym
        # Also check children (methods within classes)
        for child in getattr(sym, 'children', []):
            if child.line <= line_number <= child.end_line:
                if containing is None or child.line >= containing.line:
                    containing = child

    if not containing:
        # No containing symbol — try nearest preceding symbol
        best = None
        for sym in entry.symbols:
            if sym.line <= line_number:
                if best is None or sym.line > best.line:
                    best = sym
        containing = best

    if not containing:
        return _expand_window(file_path, line_number)

    start_line = containing.line
    end_line = containing.end_line or start_line

    try:
        with open(file_path, "r") as f:
            lines = f.readlines()
    except (FileNotFoundError, PermissionError):
        return None

    # Ensure end_line doesn't exceed file
    end_line = min(end_line, len(lines))

    # Trim trailing blanks
    while end_line > start_line and not lines[end_line - 1].strip():
        end_line -= 1

    source = "".join(lines[start_line - 1:end_line])

    name = containing.name or ""
    kind = containing.kind or "function"
    # Normalize kind to node_type
    kind_map = {
        "class": "class", "struct": "class", "interface": "class",
        "enum": "class", "trait": "class",
        "method": "method", "impl_method": "method",
        "function": "function", "func": "function",
    }
    node_type = kind_map.get(kind, kind)

    signature = None
    if signatures_only:
        sig = containing.signature or ""
        if sig:
            signature = sig
        else:
            # Use first line as signature fallback
            first_line = lines[start_line - 1].rstrip() if start_line <= len(lines) else name
            signature = first_line

    return CodeContext(
        file_path=file_path, start_line=start_line, end_line=end_line,
        match_line=line_number, node_type=node_type, name=name,
        source=source, language=entry.lang, signature=signature,
    )


def _expand_window(file_path: str, line_number: int,
                   context: int = 10) -> CodeContext | None:
    """Fallback: return a fixed window around the match."""
    try:
        with open(file_path, "r") as f:
            lines = f.readlines()
    except (FileNotFoundError, PermissionError):
        return None

    start = max(1, line_number - context)
    end = min(len(lines), line_number + context)
    source = "".join(lines[start - 1:end])

    ext = os.path.splitext(file_path)[1].lower()
    ext_to_lang = {
        ".py": "python", ".js": "javascript", ".ts": "typescript",
        ".go": "go", ".rs": "rust", ".rb": "ruby", ".java": "java",
        ".c": "c", ".cpp": "cpp", ".cs": "csharp",
    }

    return CodeContext(
        file_path=file_path, start_line=start, end_line=end,
        match_line=line_number, node_type="context", name="",
        source=source, language=ext_to_lang.get(ext),
    )


def deduplicate_contexts(contexts: list[CodeContext]) -> list[CodeContext]:
    """Remove duplicate expansions (same function from multiple match lines)."""
    seen = set()
    unique = []
    for ctx in contexts:
        key = (ctx.file_path, ctx.start_line, ctx.end_line)
        if key not in seen:
            seen.add(key)
            unique.append(ctx)
    return unique

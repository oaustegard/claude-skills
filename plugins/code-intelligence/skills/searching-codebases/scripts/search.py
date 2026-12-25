#!/usr/bin/env python3
"""
Unified code search: regex (n-gram indexed) and semantic (TF-IDF).

Usage:
    # Auto-detect query type
    python search.py /path/to/repo "def handle_error"
    python search.py /path/to/repo "retry logic with backoff"

    # Explicit mode
    python search.py /path/to/repo "class.*Error" --regex
    python search.py /path/to/repo "error handling" --semantic

    # Multiple queries
    python search.py /path/to/repo "def test_" "import os" "TODO|FIXME"

    # GitHub repo
    python search.py https://github.com/org/repo "authentication flow"

    # Expand to full function bodies via tree-sitting AST
    python search.py /path/to/repo "query" --expand

    # Benchmark regex search: indexed vs brute-force
    python search.py /path/to/repo "pattern" --benchmark

    # JSON output
    python search.py /path/to/repo "query" --json
"""

import argparse
import json
import os
import subprocess
import sys
import time

# Add script directory to path
sys.path.insert(0, os.path.dirname(__file__))

from resolve import count_files, resolve

# Regex metacharacters that signal "this is a regex, not natural language"
_REGEX_META = {'*', '+', '?', '[', ']', '(', ')', '{', '}', '|', '^', '$', '\\', '.'}
# Only flag as regex if the "exotic" ones appear (not just . or parens)
_STRONG_REGEX_META = {'*', '+', '?', '[', ']', '{', '}', '^', '$', '\\', '|'}


# @lat: [[code-intelligence#Multi-Modal Search]]
def detect_mode(query: str) -> str:
    """
    Heuristic: is this query a regex/literal or a conceptual search?

    Returns "regex" or "semantic".
    """
    # Explicit regex markers
    if any(c in query for c in _STRONG_REGEX_META):
        return "regex"

    # Short queries with code-like tokens → regex (literal search)
    words = query.split()
    if len(words) <= 3:
        # Looks like code: contains underscores, dots, camelCase, parens
        if any(c in query for c in "_.()"):
            return "regex"
        # Single identifier
        if len(words) == 1:
            return "regex"

    # Multi-word queries without code markers → semantic
    if len(words) >= 3:
        return "semantic"

    return "regex"


def search_regex(root: str, queries: list, expand: bool = False,
                 benchmark: bool = False, verbose: bool = False,
                 skip_dirs: set = None) -> dict:
    """
    Regex/literal search using sparse n-gram index.

    Returns {query: [matches]} where each match has file, line, text,
    and optionally context (expanded function).
    """
    from ngram_index import NgramIndex, _brute_force_search

    # Build index
    index = NgramIndex()
    file_count = count_files(root, skip_dirs)

    # Skip indexing for tiny codebases — just use ripgrep directly
    if file_count < 20 and not benchmark:
        if verbose:
            print(f"Small codebase ({file_count} files), using direct search", file=sys.stderr)
        results = {}
        for q in queries:
            from ngram_index import DEFAULT_SKIP_DIRS, _brute_force_search
            matches = _brute_force_search(q, root, skip_dirs or DEFAULT_SKIP_DIRS)
            results[q] = _maybe_expand(matches, root, expand)
        return results

    index.build(root, skip_dirs=skip_dirs,
                use_frequency_weights=True, verbose=verbose)

    if verbose:
        s = index.stats
        print(f"Index: {s['files_indexed']} files, {s['unique_ngrams']:,} n-grams, "
              f"{s['index_time_ms']:.0f}ms", file=sys.stderr)

    results = {}
    for q in queries:
        if benchmark:
            _run_benchmark(index, q, root, skip_dirs or set())
        else:
            matches = index.search(q, root, max_results=500, verbose=verbose)
            results[q] = _maybe_expand(matches, root, expand)

    return results


def search_semantic(root: str, queries: list, expand: bool = False,
                    verbose: bool = False, skip_dirs: set = None) -> dict:
    """
    Semantic search using TF-IDF over code chunks.

    Returns {query: [matches]} with file, line, text, score.
    """
    # Ensure sklearn is available
    try:
        from code_rag import Index
    except ImportError:
        subprocess.run(
            ["uv", "pip", "install", "scikit-learn", "--system"],
            capture_output=True,
        )
        from code_rag import Index

    index = Index()
    index.build(root, skip_dirs=skip_dirs)

    if verbose:
        s = index.stats()
        print(f"TF-IDF index: {s.get('chunks', 0)} chunks, {s.get('vocabulary', 0)} terms, "
              f"{s.get('build_ms', 0)}ms", file=sys.stderr)

    results = {}
    for q in queries:
        hits = index.search(q, top_k=20)
        matches = []
        for chunk, score in hits:
            matches.append({
                "file": os.path.join(root, chunk.file) if not os.path.isabs(chunk.file) else chunk.file,
                "line": chunk.line,
                "text": chunk.text[:200],
                "score": round(score, 4),
                "kind": chunk.kind,
                "name": chunk.name,
            })
        results[q] = _maybe_expand(matches, root, expand)

    return results


def _maybe_expand(matches: list, root: str, expand: bool) -> list:
    """Optionally expand matches to full function context."""
    if not expand:
        return matches

    from context import expand_match

    contexts = []
    for m in matches:
        ctx = expand_match(m["file"], m["line"], root, signatures_only=False)
        if ctx:
            m["context"] = {
                "name": ctx.name,
                "type": ctx.node_type,
                "start_line": ctx.start_line,
                "end_line": ctx.end_line,
                "source": ctx.source,
            }
    return matches


def _run_benchmark(index, pattern, root, skip_dirs):
    """Compare indexed search vs brute-force ripgrep."""
    from ngram_index import _brute_force_search

    t0 = time.monotonic()
    indexed = index.search(pattern, root, max_results=5000, verbose=False)
    t_idx = (time.monotonic() - t0) * 1000

    t0 = time.monotonic()
    brute = _brute_force_search(pattern, root, skip_dirs, max_results=5000)
    t_brute = (time.monotonic() - t0) * 1000

    idx_files = {m["file"] for m in indexed}
    brute_files = {m["file"] for m in brute}
    missed = brute_files - idx_files

    print(f"\n{'='*60}")
    print(f"BENCHMARK: '{pattern}'")
    print(f"{'='*60}")
    print(f"  Indexed:  {t_idx:8.1f}ms  ({len(indexed)}{'+ capped' if indexed.capped else ''} matches, {len(idx_files)} files)")
    print(f"  Brute rg: {t_brute:8.1f}ms  ({len(brute)}{'+ capped' if brute.capped else ''} matches, {len(brute_files)} files)")
    for note in indexed.notes:
        print(f"  note: {note}")
    if t_brute > 0:
        print(f"  Speedup:  {t_brute / max(t_idx, 0.1):.1f}x")
    if missed:
        print(f"  ⚠ Missed: {len(missed)} files")
    elif not (idx_files - brute_files):
        print("  ✓ Results match")


def format_results(results: dict, root: str, output_json: bool = False) -> str:
    """Format search results for display."""
    if output_json:
        # The JSON shape is {query: [matches]}, so incompleteness goes to stderr
        for q, matches in results.items():
            for c in getattr(matches, "capped", []):
                print(f"note: '{q}' results capped at {c}; more exist", file=sys.stderr)
            for n in getattr(matches, "notes", []):
                print(f"note: {n}", file=sys.stderr)
        # Make paths relative
        for q, matches in results.items():
            for m in matches:
                try:
                    m["file"] = os.path.relpath(m["file"], root)
                except ValueError:
                    pass
        return json.dumps(results, indent=2)

    lines = []
    for query, matches in results.items():
        if len(results) > 1:
            lines.append(f"\n--- {query} ---")

        capped = getattr(matches, "capped", [])
        notes = [f"  note: {n}" for n in getattr(matches, "notes", [])]
        if not matches:
            lines.append("No matches found.")
            lines.extend(notes)
            continue

        if capped:
            lines.append(f"{len(matches)}+ matches (capped at {', '.join(capped)}; more exist)")
        else:
            lines.append(f"{len(matches)} match{'es' if len(matches) != 1 else ''}")
        lines.extend(notes)

        for m in matches[:30]:
            try:
                rel = os.path.relpath(m["file"], root)
            except ValueError:
                rel = m["file"]

            if "score" in m:
                lines.append(f"  {rel}:{m['line']}  [{m['score']:.3f}]  {m.get('name', '')}")
            else:
                text = m["text"][:150].rstrip()
                lines.append(f"  {rel}:{m['line']}: {text}")

            if "context" in m:
                ctx = m["context"]
                lines.append(f"    → {ctx['type']} {ctx['name']} "
                             f"(lines {ctx['start_line']}-{ctx['end_line']})")
                lines.extend(f"      {s}" for s in ctx["source"].splitlines())

        if len(matches) > 30:
            lines.append(f"  ... and {len(matches) - 30} more")

    return "\n".join(lines)


def run_lsp_query(root: str, symbol: str, op: str, json_out: bool,
                  verbose: bool) -> None:
    """Binding-resolved (pyright) tier for Python symbols, with soft fallback.

    On any condition where the binding-resolved answer can't be produced
    (non-Python target, pyright/node absent, client unimportable), emit a
    one-line degradation note and fall back to the regex text path so the user
    still gets results.
    """
    from lsp_refs import LspUnavailable, format_lsp, lsp_query

    try:
        result = lsp_query(root, symbol, op=op, verbose=verbose)
    except LspUnavailable as e:
        print(f"[python-lsp unavailable: {e}] falling back to regex text search",
              file=sys.stderr)
        results = search_regex(root, [symbol], verbose=verbose)
        print(format_results(results, root, json_out))
        return
    print(format_lsp(result, root, json_out))


def main():
    parser = argparse.ArgumentParser(description="Unified code search")
    parser.add_argument("source", help="Path, GitHub URL, 'uploads', or 'project'")
    parser.add_argument("queries", nargs="*", help="Search queries")
    parser.add_argument("--regex", action="store_true", help="Force regex mode")
    parser.add_argument("--semantic", action="store_true", help="Force semantic mode")
    parser.add_argument("--expand", action="store_true", help="Expand to full function bodies")
    parser.add_argument("--benchmark", action="store_true", help="Benchmark indexed vs brute-force")
    parser.add_argument("--refs", metavar="SYMBOL", default=None,
                        help="Binding-resolved references for a Python SYMBOL (pyright; "
                             "excludes same-named unrelated symbols)")
    parser.add_argument("--def", dest="defn", metavar="SYMBOL", default=None,
                        help="Binding-resolved go-to-definition for a Python SYMBOL "
                             "(follows imports across files)")
    parser.add_argument("--hover", metavar="SYMBOL", default=None,
                        help="Inferred type/signature for a Python SYMBOL (pyright)")
    parser.add_argument("--branch", default=None,
                        help="Git branch for GitHub URLs (default: the URL's /tree/ ref, else main)")
    parser.add_argument("--skip", default=None, help="Comma-separated directories to skip")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("-v", "--verbose", action="store_true")

    args = parser.parse_args()

    # Resolve source
    root = resolve(args.source, args.branch)
    if args.verbose:
        print(f"Resolved: {root} ({count_files(root)} files)", file=sys.stderr)

    # Binding-resolved tier (Python only, engaged lazily). Mutually exclusive
    # with the text-search queries — these answer a single symbol query.
    lsp_ops = [("references", args.refs), ("definition", args.defn), ("hover", args.hover)]
    active = [(op, sym) for op, sym in lsp_ops if sym]
    if active:
        if len(active) > 1:
            parser.error("--refs / --def / --hover are mutually exclusive")
        op, symbol = active[0]
        run_lsp_query(root, symbol, op, args.json, args.verbose)
        return

    if not args.queries:
        parser.error("no queries given (provide search terms, or use --refs/--def/--hover)")

    skip_dirs = None
    if args.skip:
        from ngram_index import DEFAULT_SKIP_DIRS
        skip_dirs = DEFAULT_SKIP_DIRS | set(args.skip.split(","))

    # Route queries
    all_results = {}
    for query in args.queries:
        if args.regex:
            mode = "regex"
        elif args.semantic:
            mode = "semantic"
        else:
            mode = detect_mode(query)

        if args.verbose:
            print(f"Query: '{query}' → {mode} mode", file=sys.stderr)

    # Batch by mode for efficiency (one index build per mode)
    regex_queries = []
    semantic_queries = []
    for query in args.queries:
        if args.regex:
            regex_queries.append(query)
        elif args.semantic:
            semantic_queries.append(query)
        else:
            mode = detect_mode(query)
            if mode == "regex":
                regex_queries.append(query)
            else:
                semantic_queries.append(query)

    if regex_queries:
        results = search_regex(root, regex_queries, expand=args.expand,
                               benchmark=args.benchmark, verbose=args.verbose,
                               skip_dirs=skip_dirs)
        all_results.update(results)

    if semantic_queries:
        results = search_semantic(root, semantic_queries, expand=args.expand,
                                  verbose=args.verbose, skip_dirs=skip_dirs)
        all_results.update(results)

    # --benchmark reports regex queries itself; semantic ones still need printing
    if args.benchmark and semantic_queries:
        print("note: --benchmark only measures regex queries", file=sys.stderr)
    if all_results or not args.benchmark:
        print(format_results(all_results, root, args.json))


if __name__ == "__main__":
    main()

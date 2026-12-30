"""
tree-sitting engine: AST cache + symbol extraction using tree-sitter.

Parses source files, caches ASTs in memory, and provides query APIs.
Designed to be held in a long-lived process (MCP server) for fast queries.
"""

import fnmatch
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

# Grammar sources, tried in order per language (first that loads wins):
#   1. user-built  $TREESIT_PARSERS_DIR or ~/.cache/tree-sitting/parsers,
#                  libtree_sitter_<lang>.{dylib,so} compiled on this host
#   2. bundled     parsers/libtree_sitter_<lang>.so (Linux x86_64) or .dylib
#                  (macOS universal), built by scripts/build_grammars.py
#   3. PyPI wheel  `pip install tree-sitter-<lang>` — e.g. Linux arm64
# We deliberately do NOT depend on tree-sitter-language-pack: its 1.6.x
# wheel layout is broken in the Claude.ai container and it downloads grammars
# at runtime from a domain outside the network allowlist.
_parsers: dict = {}
_languages: dict = {}
_grammar_sources: dict = {}  # lang -> 'user' | 'bundled' | 'wheel' | None
_PARSERS_DIR = Path(__file__).parent.parent / 'parsers'
_BUNDLED_EXT = '.dylib' if sys.platform == 'darwin' else '.so'

# The languages this skill extracts symbols for; a missing grammar for one of
# these is worth a warning. Other EXT_TO_LANG entries load if a wheel exists.
CORE_LANGS = ('python', 'javascript', 'typescript', 'tsx', 'go', 'rust',
              'ruby', 'java', 'c', 'html', 'markdown', 'mojo')

# lang -> (module, function) where the wheel's naming isn't tree_sitter_<lang>.language
_WHEEL_OVERRIDES = {
    'typescript': ('tree_sitter_typescript', 'language_typescript'),
    'tsx': ('tree_sitter_typescript', 'language_tsx'),
}


def _wheel_package(lang: str) -> str | None:
    """PyPI package that provides lang's grammar, or None if there isn't one."""
    if lang == 'mojo':
        return None
    module = _WHEEL_OVERRIDES.get(lang, (f'tree_sitter_{lang}',))[0]
    return module.replace('_', '-')


def _user_parsers_dir() -> Path:
    env = os.environ.get('TREESIT_PARSERS_DIR')
    return Path(env) if env else Path.home() / '.cache' / 'tree-sitting' / 'parsers'


def _load_shared_lib(path: Path, lang: str):
    """Load a tree_sitter.Language from a compiled grammar via ctypes, or None."""
    try:
        from ctypes import CDLL, c_char_p, c_void_p, py_object, pythonapi

        from tree_sitter import Language
    except ImportError:
        return None
    try:
        lib = CDLL(str(path))
        fn = getattr(lib, f'tree_sitter_{lang}')
        fn.restype = c_void_p
        # Wrap the pointer in a PyCapsule — the forward-compatible
        # tree_sitter.Language API since 0.23.
        pythonapi.PyCapsule_New.restype = py_object
        pythonapi.PyCapsule_New.argtypes = [c_void_p, c_char_p, c_void_p]
        capsule = pythonapi.PyCapsule_New(fn(), b"tree_sitter.Language", None)
        return Language(capsule)
    except Exception:
        # Wrong OS/arch (an ELF .so on macOS raises OSError here), missing
        # symbol, or an ABI the binding rejects.
        return None


def _load_wheel(lang: str):
    """Load a tree_sitter.Language from an installed tree-sitter-<lang> wheel, or None."""
    module, func = _WHEEL_OVERRIDES.get(lang, (f'tree_sitter_{lang}', 'language'))
    try:
        import importlib

        from tree_sitter import Language
        return Language(getattr(importlib.import_module(module), func)())
    except Exception:
        return None


def _load_language(lang: str):
    """Load lang's grammar from the first source that works; None if none does."""
    for source, candidates in (
        ('user', [_user_parsers_dir() / f'libtree_sitter_{lang}{ext}'
                  for ext in ('.dylib', '.so')]),
        ('bundled', [_PARSERS_DIR / f'libtree_sitter_{lang}{_BUNDLED_EXT}']),
    ):
        for path in candidates:
            if path.is_file():
                language = _load_shared_lib(path, lang)
                if language is not None:
                    _grammar_sources[lang] = source
                    return language
    language = _load_wheel(lang)
    _grammar_sources[lang] = 'wheel' if language is not None else None
    return language


def _get_language(lang: str):
    """Memoized _load_language."""
    if lang not in _languages:
        _languages[lang] = _load_language(lang)
    return _languages[lang]


def grammar_source(lang: str) -> str | None:
    """Where lang's grammar loaded from ('user'/'bundled'/'wheel'), or None."""
    _get_language(lang)
    return _grammar_sources.get(lang)


def missing_grammar_hint(langs) -> str | None:
    """One-line install hint for CORE_LANGS in langs whose grammar didn't load."""
    missing = sorted(lang for lang in set(langs) if lang in CORE_LANGS and _get_language(lang) is None)
    if not missing:
        return None
    pkgs = sorted({pkg for lang in missing if (pkg := _wheel_package(lang))})
    parts = [f"no grammar for {', '.join(missing)} — those files were skipped."]
    if pkgs:
        parts.append(f"Fix: pip install tree-sitter {' '.join(pkgs)}")
    build = Path(__file__).parent / 'build_grammars.py'
    parts.append(f"Or compile them: python3 {build} {' '.join(missing)}")
    return ' '.join(parts)

EXT_TO_LANG = {
    '.py': 'python', '.pyi': 'python',
    '.js': 'javascript', '.jsx': 'javascript', '.mjs': 'javascript',
    '.ts': 'typescript', '.tsx': 'tsx',
    '.go': 'go',
    '.rs': 'rust',
    '.rb': 'ruby',
    '.java': 'java',
    '.c': 'c', '.h': 'c',
    '.cpp': 'cpp', '.cc': 'cpp', '.cxx': 'cpp', '.hpp': 'cpp', '.hh': 'cpp',
    '.cs': 'c_sharp',
    '.swift': 'swift',
    '.kt': 'kotlin', '.kts': 'kotlin',
    '.scala': 'scala',
    '.html': 'html', '.htm': 'html',
    '.css': 'css',
    '.md': 'markdown',
    '.json': 'json',
    '.yaml': 'yaml', '.yml': 'yaml',
    '.toml': 'toml',
    '.lua': 'lua',
    '.sh': 'bash', '.bash': 'bash',
    '.el': 'elisp',
    '.zig': 'zig',
    '.ex': 'elixir', '.exs': 'elixir',
    '.mojo': 'mojo', '.🔥': 'mojo',
}

DEFAULT_SKIP = {
    '.git', 'node_modules', '__pycache__', '.venv', 'venv', 'dist', 'build',
    '.next', '.mypy_cache', '.pytest_cache', '.tox', 'target', '.cache',
    'vendor', 'coverage', '.eggs', '*.egg-info',
}

# Cache format version — bump this to invalidate all existing caches
CACHE_FORMAT_VERSION = 3


def _skip_dir(name: str, skip: set[str]) -> bool:
    """True if a directory name is in `skip`, or matches a `*` pattern in it."""
    return name in skip or any('*' in p and fnmatch.fnmatch(name, p) for p in skip)


def cache_path_for(root: str) -> Path:
    """Determine deterministic cache file path for a root directory.

    Honors TREESIT_CACHE_DIR environment variable if set, otherwise uses
    system temp directory. Filename derived from SHA256 of resolved abspath.

    Args:
        root: Source root path (may contain symlinks or be relative)

    Returns:
        pathlib.Path to cache file (may not exist)
    """
    # Resolve to absolute canonical path
    root_resolved = str(Path(root).resolve())

    # Determine cache directory
    cache_dir_env = os.environ.get('TREESIT_CACHE_DIR')
    if cache_dir_env:
        cache_dir = Path(cache_dir_env)
    else:
        cache_dir = Path(tempfile.gettempdir()) / 'treesit-cache'

    # Ensure cache directory exists
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Derive filename from SHA256 of resolved path
    cache_hash = hashlib.sha256(root_resolved.encode()).hexdigest()

    return cache_dir / f'{cache_hash}.json'


@dataclass
class Symbol:
    name: str
    kind: str
    file: str  # relative path
    line: int
    end_line: int
    signature: str | None = None
    doc: str | None = None
    children: list['Symbol'] = field(default_factory=list)

    def to_dict(self, include_children=True) -> dict:
        d = {
            'name': self.name,
            'kind': self.kind,
            'file': self.file,
            'line': self.line,
            'end_line': self.end_line,
        }
        if self.signature:
            d['signature'] = self.signature
        if self.doc:
            d['doc'] = self.doc
        if include_children and self.children:
            d['children'] = [c.to_dict(include_children=False) for c in self.children]
        return d

    @staticmethod
    def from_dict(d: dict) -> 'Symbol':
        """Deserialize a Symbol from a dict (from cache JSON).

        Reconstructs one level of children (to_dict stores one level).
        """
        children = []
        if d.get('children'):
            for child_dict in d['children']:
                children.append(Symbol.from_dict(child_dict))

        return Symbol(
            name=d['name'],
            kind=d['kind'],
            file=d['file'],
            line=d['line'],
            end_line=d['end_line'],
            signature=d.get('signature'),
            doc=d.get('doc'),
            children=children,
        )

    def format_oneline(self) -> str:
        """Format as a concise one-line string."""
        parts = [f"{self.name} ({self.kind})"]
        if self.signature:
            parts.append(f"`{self.signature}`")
        parts.append(f":{self.line}-{self.end_line}")
        if self.doc:
            parts.append(f"— {self.doc}")
        return ' '.join(parts)


def _get_parser(lang: str):
    """Get or create a cached parser for the given language.

    Returns None if the grammar isn't bundled (or fails to load). Callers
    handle None by skipping the file — the same behaviour the scan loop
    already expects.
    """
    if lang not in _parsers:
        try:
            from tree_sitter import Parser
        except ImportError:
            _parsers[lang] = None
            return None

        language = _get_language(lang)
        if language is None:
            _parsers[lang] = None
        else:
            try:
                _parsers[lang] = Parser(language)
            except Exception:
                _parsers[lang] = None
    return _parsers[lang]


def _get_text(node, source: bytes) -> str:
    return source[node.start_byte:node.end_byte].decode('utf-8', errors='replace')


def _first_doc_line(text: str) -> str:
    """Extract first meaningful line from a comment."""
    text = text.strip()
    # Strip comment markers
    for prefix in ('/**', '/*', '///', '//', '#'):
        text = text.removeprefix(prefix)
    text = text.rstrip('*/').strip()
    for line in text.split('\n'):
        line = line.strip().lstrip('*#/').strip()
        if line and not line.startswith('@') and not line.startswith('\\'):
            return line
    return ''


def _preceding_doc(siblings: list, idx: int, source: bytes) -> str | None:
    """Get doc comment preceding siblings[idx]."""
    if idx <= 0:
        return None
    target_line = siblings[idx].start_point[0]
    prev = siblings[idx - 1]
    if prev.type != 'comment':
        return None
    if target_line - prev.end_point[0] > 1:
        return None
    text = _get_text(prev, source)
    result = _first_doc_line(text)
    return result if result else None


def _python_docstring(node, source: bytes) -> str | None:
    """Extract docstring from Python function/class body."""
    for child in node.children:
        if child.type == 'block':
            for stmt in child.children:
                # New grammar: string directly in block
                if stmt.type == 'string':
                    text = _get_text(stmt, source).strip('"""').strip("'''").strip()
                    return text.split('\n')[0].strip() or None
                # Old grammar: string inside expression_statement
                if stmt.type == 'expression_statement':
                    for expr in stmt.children:
                        if expr.type == 'string':
                            text = _get_text(expr, source).strip('"""').strip("'''").strip()
                            return text.split('\n')[0].strip() or None
                elif stmt.type != 'comment':
                    break
            break
    return None


# ─── Extractors ───────────────────────────────────────────────────────────

def _unwrap_decorated(node):
    """Return the def/class inside a ``decorated_definition``, else the node.

    Python's grammar wraps ``@deco\\ndef f(): ...`` in a ``decorated_definition``
    whose payload is the real ``function_definition`` / ``class_definition``. A
    walk that matches only the bare types drops every decorated symbol, which in
    practice is much of a module's public API surface.

    The unwrapped node is deliberately what gets recorded, so ``line`` points at
    the ``def`` rather than at the first decorator. Callers that seed a language
    server from these positions (searching-codebases ``--refs``/``--def``) need
    the line the symbol token is actually on.

    The other extractors survive wrapper nodes already: ``_extract_generic``
    recurses two levels, and the JS path unwraps ``export_statement`` explicitly.
    Python's extractor is the only non-recursing one, so it needs this.
    """
    if node.type == 'decorated_definition':
        for c in node.children:
            if c.type in ('function_definition', 'class_definition'):
                return c
    return node


def _extract_python(tree, source: bytes, relpath: str) -> list[Symbol]:
    symbols = []
    module = tree.root_node
    children = [_unwrap_decorated(n) for n in module.children]
    for i, node in enumerate(children):
        if node.type == 'function_definition':
            name = next((_get_text(c, source) for c in node.children if c.type == 'identifier'), '')
            if name and not name.startswith('_'):
                sig = next((_get_text(c, source) for c in node.children if c.type == 'parameters'), None)
                doc = _python_docstring(node, source)
                sym = Symbol(name=name, kind='function', file=relpath, line=node.start_point[0]+1,
                             end_line=node.end_point[0]+1, signature=sig, doc=doc)
                # Extract methods if it's weirdly at module level (rare)
                symbols.append(sym)
        elif node.type == 'class_definition':
            name = next((_get_text(c, source) for c in node.children if c.type == 'identifier'), '')
            if name and not name.startswith('_'):
                doc = _python_docstring(node, source)
                sym = Symbol(name=name, kind='class', file=relpath, line=node.start_point[0]+1,
                             end_line=node.end_point[0]+1, doc=doc)
                # Extract methods
                for child in node.children:
                    if child.type == 'block':
                        for sc in (_unwrap_decorated(c) for c in child.children):
                            if sc.type == 'function_definition':
                                mname = next((_get_text(c, source) for c in sc.children if c.type == 'identifier'), '')
                                if mname:
                                    msig = next((_get_text(c, source) for c in sc.children if c.type == 'parameters'), None)
                                    mdoc = _python_docstring(sc, source)
                                    sym.children.append(Symbol(
                                        name=mname, kind='method', file=relpath,
                                        line=sc.start_point[0]+1, end_line=sc.end_point[0]+1,
                                        signature=msig, doc=mdoc))
                symbols.append(sym)
    return symbols


def _extract_c(tree, source: bytes, relpath: str) -> list[Symbol]:
    symbols = []
    containers = {'preproc_ifdef', 'preproc_ifndef', 'preproc_if', 'preproc_else',
                  'preproc_elif', 'linkage_specification', 'declaration_list'}

    def collect(node):
        for child in node.children:
            if child.type in containers:
                yield from collect(child)
            else:
                yield child

    nodes = list(collect(tree.root_node))

    def find_func_name(node):
        for c in node.children:
            if c.type == 'function_declarator':
                for cc in c.children:
                    if cc.type == 'identifier':
                        return _get_text(cc, source)
            if c.type == 'pointer_declarator':
                result = find_func_name(c)
                if result:
                    return result
        return ''

    def return_type(node):
        parts = []
        for c in node.children:
            if c.type in ('function_declarator', 'pointer_declarator', 'compound_statement'):
                break
            if c.type == 'storage_class_specifier':
                continue
            if c.type in ('primitive_type', 'type_identifier', 'sized_type_specifier', 'type_qualifier'):
                parts.append(_get_text(c, source))
        has_ptr = any(c.type == 'pointer_declarator' for c in node.children)
        rt = ' '.join(parts)
        return (rt + ' *').strip() if has_ptr else rt

    def params(node):
        def find_fd(n):
            for c in n.children:
                if c.type == 'function_declarator':
                    return c
                if c.type == 'pointer_declarator':
                    r = find_fd(c)
                    if r: return r
            return None
        fd = find_fd(node)
        if fd:
            for c in fd.children:
                if c.type == 'parameter_list':
                    return ' '.join(_get_text(c, source).split())
        return ''

    def is_static(node):
        return any(c.type == 'storage_class_specifier' and _get_text(c, source) == 'static'
                   for c in node.children)

    for i, node in enumerate(nodes):
        if node.type == 'function_definition' and not is_static(node):
            name = find_func_name(node)
            if name:
                rt = return_type(node)
                p = params(node)
                sig = f"{p} -> {rt}" if rt else p
                doc = _preceding_doc(nodes, i, source)
                symbols.append(Symbol(name=name, kind='function', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      signature=sig, doc=doc))

        elif node.type == 'declaration' and not is_static(node):
            has_fd = any(c.type in ('function_declarator', 'pointer_declarator') for c in node.children)
            if has_fd:
                name = find_func_name(node)
                if name:
                    rt = return_type(node)
                    p = params(node)
                    sig = f"{p} -> {rt}" if rt else p
                    doc = _preceding_doc(nodes, i, source)
                    symbols.append(Symbol(name=name, kind='function', file=relpath,
                                          line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                          signature=sig, doc=doc))

        elif node.type == 'type_definition':
            name = next((_get_text(c, source) for c in node.children if c.type == 'type_identifier'), '')
            kind = 'typedef'
            for c in node.children:
                if c.type == 'struct_specifier': kind = 'struct'
                elif c.type == 'enum_specifier': kind = 'enum'
                elif c.type == 'union_specifier': kind = 'union'
            if name:
                doc = _preceding_doc(nodes, i, source)
                symbols.append(Symbol(name=name, kind=kind, file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1, doc=doc))

        elif node.type == 'struct_specifier':
            name = next((_get_text(c, source) for c in node.children if c.type == 'type_identifier'), '')
            if name:
                doc = _preceding_doc(nodes, i, source)
                symbols.append(Symbol(name=name, kind='struct', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1, doc=doc))

        elif node.type == 'enum_specifier':
            name = next((_get_text(c, source) for c in node.children if c.type == 'type_identifier'), '')
            if name:
                doc = _preceding_doc(nodes, i, source)
                symbols.append(Symbol(name=name, kind='enum', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1, doc=doc))

        elif node.type == 'preproc_def':
            name = next((_get_text(c, source) for c in node.children if c.type == 'identifier'), '')
            value = next((_get_text(c, source).strip() for c in node.children if c.type == 'preproc_arg'), '')
            if name and name.isupper() and value:
                symbols.append(Symbol(name=name, kind='define', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.start_point[0]+1,
                                      signature=value))

    return symbols


def _extract_go(tree, source: bytes, relpath: str) -> list[Symbol]:
    """Extract symbols from Go AST with signatures and receiver method grouping."""
    symbols = []
    receiver_methods: dict[str, list[Symbol]] = {}  # type_name -> [method Symbols]

    def func_sig(node, skip_receiver: bool = False) -> str | None:
        params = None
        result = None
        seen_pl = 0
        for c in node.children:
            if c.type == 'parameter_list':
                seen_pl += 1
                if skip_receiver and seen_pl == 1:
                    continue
                params = _get_text(c, source)
            elif params is not None and c.type in (
                'type_identifier', 'pointer_type', 'qualified_type',
                'slice_type', 'map_type', 'interface_type', 'parameter_list',
            ):
                if c.type == 'parameter_list':
                    result = _get_text(c, source)  # multi-return
                else:
                    result = _get_text(c, source)
        if params:
            return f"{params} {result}" if result else params
        return None

    top = list(tree.root_node.children)

    def visit(node, siblings=None, idx=None):
        if node.type == 'function_declaration':
            name = next((_get_text(c, source) for c in node.children if c.type == 'identifier'), '')
            if name:
                sig = func_sig(node)
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='function', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      signature=sig, doc=doc))

        elif node.type == 'method_declaration':
            recv_type = None
            mname = None
            for c in node.children:
                if c.type == 'parameter_list' and recv_type is None:
                    for p in c.children:
                        if p.type == 'parameter_declaration':
                            for s in p.children:
                                if s.type == 'pointer_type':
                                    s = next((i for i in s.children if i.type == 'generic_type'), s)
                                if s.type == 'generic_type':
                                    s = next((i for i in s.children if i.type == 'type_identifier'), s)
                                if s.type == 'pointer_type':
                                    for inner in s.children:
                                        if inner.type == 'type_identifier':
                                            recv_type = _get_text(inner, source)
                                elif s.type == 'type_identifier':
                                    recv_type = _get_text(s, source)
                elif c.type == 'field_identifier':
                    mname = _get_text(c, source)
            if recv_type and mname:
                sig = func_sig(node, skip_receiver=True)
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                msym = Symbol(name=mname, kind='method', file=relpath,
                              line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                              signature=sig, doc=doc)
                receiver_methods.setdefault(recv_type, []).append(msym)

        elif node.type == 'type_declaration':
            grouped = any(c.type == '(' for c in node.children)
            for c in node.children:
                if c.type == 'type_spec':
                    name = next((_get_text(sc, source) for sc in c.children
                                 if sc.type == 'type_identifier'), '')
                    if name:
                        # Determine kind from type body
                        kind = 'type'
                        for sc in c.children:
                            if sc.type == 'struct_type':
                                kind = 'struct'
                            elif sc.type == 'interface_type':
                                kind = 'interface'
                        doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                        span = c if grouped else node
                        symbols.append(Symbol(name=name, kind=kind, file=relpath,
                                              line=span.start_point[0]+1, end_line=span.end_point[0]+1,
                                              doc=doc))

        elif node.type == 'const_declaration':
            doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
            for c in node.children:
                if c.type == 'const_spec':
                    name = next((_get_text(sc, source) for sc in c.children
                                 if sc.type == 'identifier'), '')
                    if name:
                        symbols.append(Symbol(name=name, kind='constant', file=relpath,
                                              line=c.start_point[0]+1, end_line=c.end_point[0]+1,
                                              doc=doc))
                        doc = None  # only first const in group gets doc

        elif node.type == 'var_declaration':
            # a `var ( ... )` block nests its specs in a var_spec_list
            specs = [s for c in node.children
                     for s in (c.children if c.type == 'var_spec_list' else [c])]
            for c in specs:
                if c.type == 'var_spec':
                    name = next((_get_text(sc, source) for sc in c.children
                                 if sc.type == 'identifier'), '')
                    if name:
                        symbols.append(Symbol(name=name, kind='variable', file=relpath,
                                              line=c.start_point[0]+1, end_line=c.end_point[0]+1))

        children = list(node.children)
        for i, child in enumerate(children):
            visit(child, siblings=children, idx=i)

    for i, child in enumerate(top):
        visit(child, siblings=top, idx=i)

    # Attach receiver methods to their types
    for sym in symbols:
        if sym.kind in ('struct', 'interface', 'type') and sym.name in receiver_methods:
            sym.children = receiver_methods.pop(sym.name)
    for type_name, methods in receiver_methods.items():
        symbols.append(Symbol(name=type_name, kind='type', file=relpath,
                              line=methods[0].line, end_line=methods[-1].end_line,
                              children=methods))
    return symbols


def _extract_rust(tree, source: bytes, relpath: str) -> list[Symbol]:
    """Extract symbols from Rust AST with signatures and impl method grouping."""
    symbols = []
    impl_methods: dict[str, list[Symbol]] = {}  # type_name -> [method Symbols]

    def func_sig(node) -> str | None:
        params = next((_get_text(c, source) for c in node.children
                       if c.type == 'parameters'), None)
        ret_node = node.child_by_field_name('return_type')
        ret = _get_text(ret_node, source) if ret_node else None
        if params:
            return f"{params} -> {ret}" if ret else params
        return None

    def is_pub(node) -> bool:
        return any(c.type == 'visibility_modifier' and 'pub' in _get_text(c, source)
                   for c in node.children)

    top = list(tree.root_node.children)

    def visit(node, siblings=None, idx=None):
        if node.type in ('function_item', 'struct_item', 'enum_item', 'trait_item'):
            if is_pub(node):
                name = next((_get_text(c, source) for c in node.children
                             if c.type in ('identifier', 'type_identifier')), '')
                if name:
                    kind = node.type.replace('_item', '')
                    sig = func_sig(node) if node.type == 'function_item' else None
                    doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                    symbols.append(Symbol(name=name, kind=kind, file=relpath,
                                          line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                          signature=sig, doc=doc))

        elif node.type in ('const_item', 'static_item', 'type_item'):
            if is_pub(node):
                name = next((_get_text(c, source) for c in node.children
                             if c.type in ('identifier', 'type_identifier')), '')
                if name:
                    kind_map = {'const_item': 'constant', 'static_item': 'static', 'type_item': 'type'}
                    doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                    symbols.append(Symbol(name=name, kind=kind_map[node.type], file=relpath,
                                          line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                          doc=doc))

        elif node.type == 'mod_item':
            if is_pub(node):
                name = next((_get_text(c, source) for c in node.children
                             if c.type == 'identifier'), '')
                if name:
                    doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                    symbols.append(Symbol(name=name, kind='module', file=relpath,
                                          line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                          doc=doc))

        elif node.type == 'impl_item':
            impl_type = None
            is_trait_impl = False
            # Detect trait impl: `impl Trait for Type`
            # Children: type_identifier(Trait), 'for', type_identifier(Type), declaration_list
            saw_for = False
            for c in node.children:
                if c.type == 'for':
                    saw_for = True
                    is_trait_impl = True
                elif c.type == 'type_identifier':
                    if saw_for:
                        impl_type = _get_text(c, source)  # type being implemented
                    elif impl_type is None and not saw_for:
                        impl_type = _get_text(c, source)  # might be overwritten if 'for' comes later
                elif c.type == 'generic_type':
                    for sc in c.children:
                        if sc.type == 'type_identifier':
                            if saw_for or impl_type is None:
                                impl_type = _get_text(sc, source)
                            break
                elif c.type == 'declaration_list' and impl_type:
                    decl_children = list(c.children)
                    for di, dc in enumerate(decl_children):
                        if dc.type == 'function_item':
                            # Trait impl methods don't need pub; inherent impl methods do
                            if is_trait_impl or is_pub(dc):
                                fname = next((_get_text(p, source) for p in dc.children
                                              if p.type == 'identifier'), '')
                                if fname:
                                    sig = func_sig(dc)
                                    doc = _preceding_doc(decl_children, di, source)
                                    msym = Symbol(name=fname, kind='method', file=relpath,
                                                  line=dc.start_point[0]+1, end_line=dc.end_point[0]+1,
                                                  signature=sig, doc=doc)
                                    impl_methods.setdefault(impl_type, []).append(msym)
            return  # don't recurse into impl

        children = list(node.children)
        for i, child in enumerate(children):
            visit(child, siblings=children, idx=i)

    for i, child in enumerate(top):
        visit(child, siblings=top, idx=i)

    # Attach impl methods to their types
    for sym in symbols:
        if sym.kind in ('struct', 'enum', 'trait') and sym.name in impl_methods:
            sym.children = impl_methods.pop(sym.name)
    for type_name, methods in impl_methods.items():
        symbols.append(Symbol(name=type_name, kind='type', file=relpath,
                              line=methods[0].line, end_line=methods[-1].end_line,
                              children=methods))
    return symbols


def _extract_typescript(tree, source: bytes, relpath: str) -> list[Symbol]:
    """Extract symbols from TypeScript/JavaScript AST with signatures and class hierarchy."""
    symbols = []

    def return_type(node) -> str | None:
        for c in node.children:
            if c.type in ('type_annotation', 'type_predicate_annotation'):
                return _get_text(c, source).lstrip(': ').strip()
        return None

    def func_sig(node) -> str | None:
        params = next((_get_text(c, source) for c in node.children
                       if c.type == 'formal_parameters'), None)
        if params:
            rt = return_type(node)
            return f"{params}: {rt}" if rt else params
        return None

    def class_methods(node) -> list[Symbol]:
        methods = []
        for c in node.children:
            if c.type == 'class_body':
                body_kids = list(c.children)
                for i, sc in enumerate(body_kids):
                    if sc.type == 'method_definition':
                        name = next((_get_text(p, source) for p in sc.children
                                     if p.type == 'property_identifier'), '')
                        if name:
                            sig = func_sig(sc)
                            doc = _preceding_doc(body_kids, i, source)
                            methods.append(Symbol(name=name, kind='method', file=relpath,
                                                  line=sc.start_point[0]+1, end_line=sc.end_point[0]+1,
                                                  signature=sig, doc=doc))
        return methods

    top = list(tree.root_node.children)

    def visit(node, siblings=None, idx=None):
        # Functions (named declarations)
        if node.type in ('function_declaration', 'generator_function_declaration'):
            name = next((_get_text(c, source) for c in node.children
                         if c.type == 'identifier'), '')
            if name:
                sig = func_sig(node)
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='function', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      signature=sig, doc=doc))

        # Classes
        elif node.type in ('class_declaration', 'class'):
            name = next((_get_text(c, source) for c in node.children
                         if c.type in ('type_identifier', 'identifier')), '')
            if name:
                methods = class_methods(node)
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='class', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      doc=doc, children=methods))

        # Interfaces (TS)
        elif node.type == 'interface_declaration':
            name = next((_get_text(c, source) for c in node.children
                         if c.type == 'type_identifier'), '')
            if name:
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='interface', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      doc=doc))

        # Enums and type aliases (TS)
        elif node.type in ('enum_declaration', 'type_alias_declaration'):
            name = next((_get_text(c, source) for c in node.children
                         if c.type in ('identifier', 'type_identifier')), '')
            if name:
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='enum' if node.type == 'enum_declaration' else 'type',
                                      file=relpath, line=node.start_point[0]+1,
                                      end_line=node.end_point[0]+1, doc=doc))

        # Abstract classes (TS)
        elif node.type == 'abstract_class_declaration':
            name = next((_get_text(c, source) for c in node.children
                         if c.type == 'type_identifier'), '')
            if name:
                methods = class_methods(node)
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='class', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      doc=doc, children=methods))

        # const/let = arrow function
        elif node.type == 'lexical_declaration':
            doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
            for c in node.children:
                if c.type == 'variable_declarator':
                    name = next((_get_text(p, source) for p in c.children
                                 if p.type == 'identifier'), '')
                    value = next((p for p in c.children
                                  if p.type in ('arrow_function', 'function_expression')), None)
                    if name and value:
                        sig = func_sig(value)
                        symbols.append(Symbol(name=name, kind='function', file=relpath,
                                              line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                              signature=sig, doc=doc))

        # Export wrapping — recurse into exported declarations
        elif node.type == 'export_statement':
            children = list(node.children)
            for i, child in enumerate(children):
                visit(child, siblings=children, idx=i)
            return  # don't double-recurse

        children = list(node.children)
        for i, child in enumerate(children):
            visit(child, siblings=children, idx=i)

    for i, child in enumerate(top):
        visit(child, siblings=top, idx=i)

    return symbols


def _extract_ruby(tree, source: bytes, relpath: str) -> list[Symbol]:
    """Extract symbols from Ruby AST with signatures and class/module hierarchy."""
    symbols = []

    def body_children(node) -> list[Symbol]:
        """Extract methods and nested classes/modules from a class/module body."""
        children = []
        for c in node.children:
            if c.type == 'body_statement':
                kids = list(c.children)
                for i, sc in enumerate(kids):
                    if sc.type == 'method':
                        name = next((_get_text(p, source) for p in sc.children
                                     if p.type == 'identifier'), '')
                        sig = next((_get_text(p, source) for p in sc.children
                                    if p.type == 'method_parameters'), None)
                        if name:
                            doc = _preceding_doc(kids, i, source)
                            children.append(Symbol(name=name, kind='method', file=relpath,
                                                   line=sc.start_point[0]+1, end_line=sc.end_point[0]+1,
                                                   signature=sig, doc=doc))
                    elif sc.type == 'singleton_method':
                        name = next((_get_text(p, source) for p in sc.children
                                     if p.type == 'identifier'), '')
                        sig = next((_get_text(p, source) for p in sc.children
                                    if p.type == 'method_parameters'), None)
                        if name:
                            doc = _preceding_doc(kids, i, source)
                            children.append(Symbol(name=f"self.{name}", kind='method', file=relpath,
                                                   line=sc.start_point[0]+1, end_line=sc.end_point[0]+1,
                                                   signature=sig, doc=doc))
                    elif sc.type in ('class', 'module'):
                        cname = next((_get_text(p, source) for p in sc.children
                                      if p.type in ('constant', 'scope_resolution')), '')
                        if cname:
                            doc = _preceding_doc(kids, i, source)
                            nested = body_children(sc)
                            children.append(Symbol(name=cname, kind=sc.type, file=relpath,
                                                   line=sc.start_point[0]+1, end_line=sc.end_point[0]+1,
                                                   doc=doc, children=nested))
        return children

    top = list(tree.root_node.children)

    def visit(node, siblings=None, idx=None, depth=0):
        if node.type in ('class', 'module'):
            name = next((_get_text(c, source) for c in node.children
                         if c.type in ('constant', 'scope_resolution')), '')
            if name:
                children = body_children(node)
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind=node.type, file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      doc=doc, children=children))
            return

        elif node.type == 'method' and depth == 0:
            name = next((_get_text(c, source) for c in node.children
                         if c.type == 'identifier'), '')
            sig = next((_get_text(c, source) for c in node.children
                        if c.type == 'method_parameters'), None)
            if name:
                doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
                symbols.append(Symbol(name=name, kind='function', file=relpath,
                                      line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                      signature=sig, doc=doc))

        children = list(node.children)
        for i, child in enumerate(children):
            visit(child, siblings=children, idx=i, depth=depth+1)

    for i, child in enumerate(top):
        visit(child, siblings=top, idx=i)

    return symbols


_HEADING_MARKERS = {
    'atx_h1_marker': 1, 'atx_h2_marker': 2, 'atx_h3_marker': 3,
    'atx_h4_marker': 4, 'atx_h5_marker': 5, 'atx_h6_marker': 6,
}


def _extract_markdown(tree, source: bytes, relpath: str) -> list[Symbol]:
    """Extract heading outline from Markdown AST as hierarchical symbols."""
    symbols = []

    def extract_section(node) -> Symbol | None:
        heading = None
        children = []
        for c in node.children:
            if c.type == 'atx_heading' and heading is None:
                level = 0
                text = ''
                for sc in c.children:
                    if sc.type in _HEADING_MARKERS:
                        level = _HEADING_MARKERS[sc.type]
                    elif sc.type == 'inline':
                        text = source[sc.start_byte:sc.end_byte].decode('utf-8', errors='replace').strip()
                if text:
                    heading = Symbol(name=text, kind=f'h{level}', file=relpath,
                                     line=c.start_point[0]+1, end_line=node.end_point[0]+1)
            elif c.type == 'section':
                child_sym = extract_section(c)
                if child_sym:
                    children.append(child_sym)
        if heading:
            heading.children = children
        return heading

    for child in tree.root_node.children:
        if child.type == 'section':
            sym = extract_section(child)
            if sym:
                symbols.append(sym)

    return symbols


def _extract_generic(tree, source: bytes, relpath: str, lang: str) -> list[Symbol]:
    """Generic extractor using node type heuristics. Works for many languages."""
    symbols = []
    # Walk top-level children looking for common patterns
    def visit(node, siblings=None, idx=None, depth=0):
        kind = None
        name = ''

        # Function/method definitions
        if node.type in ('function_definition', 'function_declaration', 'function_item',
                         'method_definition', 'method_declaration', 'function_signature_item'):
            kind = 'function'
            for c in node.children:
                if c.type in ('identifier', 'name', 'field_identifier', 'property_identifier'):
                    name = _get_text(c, source)
                    break

        # Class/struct/type definitions
        elif node.type in ('class_definition', 'class_declaration', 'struct_item',
                           'enum_item', 'trait_item', 'interface_declaration',
                           'type_declaration', 'type_spec'):
            kind = node.type.split('_')[0]  # 'class', 'struct', 'enum', etc.
            for c in node.children:
                if c.type in ('identifier', 'type_identifier', 'name'):
                    name = _get_text(c, source)
                    break

        if kind and name:
            doc = _preceding_doc(siblings, idx, source) if siblings and idx is not None else None
            symbols.append(Symbol(name=name, kind=kind, file=relpath,
                                  line=node.start_point[0]+1, end_line=node.end_point[0]+1,
                                  doc=doc))

        # Recurse (limited depth)
        if depth < 2:
            children = list(node.children)
            for i, child in enumerate(children):
                visit(child, siblings=children, idx=i, depth=depth+1)

    top = list(tree.root_node.children)
    for i, child in enumerate(top):
        visit(child, siblings=top, idx=i, depth=0)

    return symbols


# ─── tags.scm registry ───────────────────────────────────────────────────
# Community-maintained tree-sitter tag queries. Each returns @name + @definition.{kind}
# captures. Some include @doc for doc-comment extraction. Predicates like #strip! are
# parsed but treated as no-ops by the Python binding — we handle stripping ourselves.

TAGS_SCM: dict[str, str] = {
    'rust': '''
(struct_item name: (type_identifier) @name) @definition.class
(enum_item name: (type_identifier) @name) @definition.class
(union_item name: (type_identifier) @name) @definition.class
(type_item name: (type_identifier) @name) @definition.class
(declaration_list (function_item name: (identifier) @name) @definition.method)
(function_item name: (identifier) @name) @definition.function
(trait_item name: (type_identifier) @name) @definition.interface
(mod_item name: (identifier) @name) @definition.module
(macro_definition name: (identifier) @name) @definition.macro
''',
    'go': '''
(
  (comment)* @doc
  .
  (function_declaration
    name: (identifier) @name) @definition.function
  (#strip! @doc "^//\\\\s*")
  (#set-adjacent! @doc @definition.function)
)
(
  (comment)* @doc
  .
  (method_declaration
    name: (field_identifier) @name) @definition.method
  (#strip! @doc "^//\\\\s*")
  (#set-adjacent! @doc @definition.method)
)
(type_spec name: (type_identifier) @name) @definition.type
(type_declaration (type_spec name: (type_identifier) @name type: (interface_type))) @definition.interface
(type_declaration (type_spec name: (type_identifier) @name type: (struct_type))) @definition.class
(var_declaration (var_spec name: (identifier) @name)) @definition.constant
(const_declaration (const_spec name: (identifier) @name)) @definition.constant
''',
    'javascript': '''
(
  (comment)* @doc
  .
  (method_definition
    name: (property_identifier) @name) @definition.method
  (#not-eq? @name "constructor")
  (#strip! @doc "^[\\\\s\\\\*/]+|^[\\\\s\\\\*/]$")
  (#select-adjacent! @doc @definition.method)
)
(
  (comment)* @doc
  .
  [
    (class name: (_) @name)
    (class_declaration name: (_) @name)
  ] @definition.class
  (#strip! @doc "^[\\\\s\\\\*/]+|^[\\\\s\\\\*/]$")
  (#select-adjacent! @doc @definition.class)
)
(
  (comment)* @doc
  .
  [
    (function_expression name: (identifier) @name)
    (function_declaration name: (identifier) @name)
    (generator_function name: (identifier) @name)
    (generator_function_declaration name: (identifier) @name)
  ] @definition.function
  (#strip! @doc "^[\\\\s\\\\*/]+|^[\\\\s\\\\*/]$")
  (#select-adjacent! @doc @definition.function)
)
(
  (comment)* @doc
  .
  (lexical_declaration
    (variable_declarator
      name: (identifier) @name
      value: [(arrow_function) (function_expression)]) @definition.function)
  (#strip! @doc "^[\\\\s\\\\*/]+|^[\\\\s\\\\*/]$")
  (#select-adjacent! @doc @definition.function)
)
(
  (comment)* @doc
  .
  (variable_declaration
    (variable_declarator
      name: (identifier) @name
      value: [(arrow_function) (function_expression)]) @definition.function)
  (#strip! @doc "^[\\\\s\\\\*/]+|^[\\\\s\\\\*/]$")
  (#select-adjacent! @doc @definition.function)
)
(assignment_expression
  left: [
    (identifier) @name
    (member_expression property: (property_identifier) @name)
  ]
  right: [(arrow_function) (function_expression)]
) @definition.function
(pair
  key: (property_identifier) @name
  value: [(arrow_function) (function_expression)]) @definition.function
''',
    'typescript': '''
(function_signature name: (identifier) @name) @definition.function
(method_signature name: (property_identifier) @name) @definition.method
(abstract_method_signature name: (property_identifier) @name) @definition.method
(abstract_class_declaration name: (type_identifier) @name) @definition.class
(module name: (identifier) @name) @definition.module
(interface_declaration name: (type_identifier) @name) @definition.interface
''',
    'tsx': '''
(function_signature name: (identifier) @name) @definition.function
(method_signature name: (property_identifier) @name) @definition.method
(abstract_method_signature name: (property_identifier) @name) @definition.method
(abstract_class_declaration name: (type_identifier) @name) @definition.class
(module name: (identifier) @name) @definition.module
(interface_declaration name: (type_identifier) @name) @definition.interface
''',
    'ruby': '''
(
  (comment)* @doc
  .
  [
    (method name: (_) @name) @definition.method
    (singleton_method name: (_) @name) @definition.method
  ]
  (#strip! @doc "^#\\\\s*")
  (#select-adjacent! @doc @definition.method)
)
(alias name: (_) @name) @definition.method
(
  (comment)* @doc
  .
  [
    (class name: [(constant) @name (scope_resolution name: (_) @name)]) @definition.class
    (singleton_class value: [(constant) @name (scope_resolution name: (_) @name)]) @definition.class
  ]
  (#strip! @doc "^#\\\\s*")
  (#select-adjacent! @doc @definition.class)
)
(module name: [(constant) @name (scope_resolution name: (_) @name)]) @definition.module
''',
    'java': '''
(class_declaration name: (identifier) @name) @definition.class
(method_declaration name: (identifier) @name) @definition.method
(interface_declaration name: (identifier) @name) @definition.interface
(enum_declaration name: (identifier) @name) @definition.enum
(record_declaration name: (identifier) @name) @definition.class
''',
    'cpp': '''
(struct_specifier name: (type_identifier) @name body:(_)) @definition.class
(declaration type: (union_specifier name: (type_identifier) @name)) @definition.class
(function_declarator declarator: (identifier) @name) @definition.function
(function_declarator declarator: (field_identifier) @name) @definition.function
(function_declarator declarator: (qualified_identifier scope: (namespace_identifier) @scope name: (identifier) @name)) @definition.method
(type_definition declarator: (type_identifier) @name) @definition.type
(enum_specifier name: (type_identifier) @name) @definition.type
(class_specifier name: (type_identifier) @name) @definition.class
''',
    'c_sharp': '''
(class_declaration name: (identifier) @name) @definition.class
(interface_declaration name: (identifier) @name) @definition.interface
(method_declaration name: (identifier) @name) @definition.method
(namespace_declaration name: (identifier) @name) @definition.module
''',
    # tree-sitter-mojo ships its own queries/tags.scm; this mirrors it
    # exactly (plus a method capture for fn defs nested in a class/struct/trait
    # body, matching how the JS/TS extractor distinguishes function vs method).
    'mojo': '''
(class_definition name: (identifier) @name) @definition.class
(struct_definition name: (identifier) @name) @definition.class
(trait_definition name: (identifier) @name) @definition.interface
(function_definition name: (identifier) @name) @definition.function
(block (function_definition name: (identifier) @name) @definition.method)
(alias_declaration name: (identifier) @name) @definition.constant
(variable_declaration name: (identifier) @name) @definition.variable
''',
}

# TS/TSX inherit JS patterns for runtime definitions (tags.scm only has TS-specific extras)
# Combine: JS base + TS extras
for _ts_lang in ('typescript', 'tsx'):
    TAGS_SCM[_ts_lang] = TAGS_SCM['javascript'] + '\n' + TAGS_SCM[_ts_lang]

_query_cache: dict[str, object] = {}  # lang -> compiled Query


def _get_tags_query(lang: str):
    """Get or compile cached tags.scm query for a language."""
    if lang in _query_cache:
        return _query_cache[lang]
    scm = TAGS_SCM.get(lang)
    if not scm:
        return None
    try:
        from tree_sitter import Query
        parser = _get_parser(lang)
        if parser is None:
            _query_cache[lang] = None
            return None
        q = Query(parser.language, scm)
        _query_cache[lang] = q
        return q
    except Exception:
        _query_cache[lang] = None  # Don't retry on error
        return None


def _strip_doc_comment(text: str) -> str:
    """Strip comment markers from a doc comment node's text."""
    text = text.strip()
    # Try each comment style
    for prefix in ('/**', '/*', '///', '//', '#'):
        text = text.removeprefix(prefix)
    text = text.rstrip('*/').strip()
    # Return first meaningful line
    for line in text.split('\n'):
        line = line.strip().lstrip('*#/').strip()
        if line and not line.startswith('@') and not line.startswith('\\'):
            return line
    return ''


def _extract_via_tags(tree, source: bytes, relpath: str, lang: str) -> list[Symbol]:
    """Extract symbols using tags.scm queries. Returns empty list if no tags.scm available."""
    query = _get_tags_query(lang)
    if query is None:
        return []

    from tree_sitter import QueryCursor
    cursor = QueryCursor(query)

    # Collect definitions: (start_line, name) -> Symbol, preferring specific kinds
    KIND_PRIORITY = {'method': 3, 'interface': 2, 'class': 2, 'module': 2,
                     'macro': 2, 'type': 1, 'function': 1, 'constant': 0}
    seen: dict[tuple[int, str], Symbol] = {}  # (start_line, name) -> Symbol

    for _pat_idx, captures in cursor.matches(tree.root_node):
        # Find the definition capture
        def_key = None
        for k in captures:
            if k.startswith('definition.'):
                def_key = k
                break
        if not def_key:
            continue

        name_nodes = captures.get('name', [])
        def_nodes = captures.get(def_key, [])
        if not name_nodes or not def_nodes:
            continue

        name_text = source[name_nodes[0].start_byte:name_nodes[0].end_byte].decode('utf-8', errors='replace')
        def_node = def_nodes[0]
        kind = def_key.split('.')[-1]  # function, method, class, etc.
        start_line = def_node.start_point[0] + 1
        end_line = def_node.end_point[0] + 1

        # Extract doc from @doc capture if present
        doc = None
        doc_nodes = captures.get('doc', [])
        if doc_nodes:
            doc_text = source[doc_nodes[0].start_byte:doc_nodes[0].end_byte].decode('utf-8', errors='replace')
            doc = _strip_doc_comment(doc_text) or None

        # Dedup: prefer higher-priority kind for same (line, name)
        key = (start_line, name_text)
        existing = seen.get(key)
        if existing:
            if KIND_PRIORITY.get(kind, 0) > KIND_PRIORITY.get(existing.kind, 0):
                existing.kind = kind  # Upgrade in place
                if doc and not existing.doc:
                    existing.doc = doc
            continue

        sym = Symbol(name=name_text, kind=kind, file=relpath,
                     line=start_line, end_line=end_line, doc=doc)
        seen[key] = sym

    return list(seen.values())


# ─── Extractor dispatch ───────────────────────────────────────────────────

EXTRACTORS = {
    'python': _extract_python,
    'c': _extract_c,
    'go': _extract_go,
    'rust': _extract_rust,
    'javascript': _extract_typescript,  # same grammar family
    'typescript': _extract_typescript,
    'tsx': _extract_typescript,
    'ruby': _extract_ruby,
    'markdown': _extract_markdown,
}


def extract_symbols(tree, source: bytes, relpath: str, lang: str) -> list[Symbol]:
    """Extract symbols from a parsed tree.

    Priority: custom extractor → tags.scm → generic heuristic.
    """
    # 1. Custom extractor (language-specific, richest output)
    extractor = EXTRACTORS.get(lang)
    if extractor:
        return extractor(tree, source, relpath)
    # 2. tags.scm query (community-maintained, good coverage)
    tags_result = _extract_via_tags(tree, source, relpath, lang)
    if tags_result:
        return tags_result
    # 3. Generic heuristic fallback
    return _extract_generic(tree, source, relpath, lang)


def extract_imports(tree, source: bytes, lang: str) -> list[str]:
    """Extract import/include paths from a file."""
    imports = []
    for node in tree.root_node.children:
        if lang == 'python':
            if node.type == 'import_statement':
                for c in node.children:
                    if c.type == 'dotted_name':
                        imports.append(_get_text(c, source))
            elif node.type == 'import_from_statement':
                for c in node.children:
                    if c.type in ('dotted_name', 'relative_import'):
                        imports.append(_get_text(c, source))
                        break
        elif lang in ('c', 'cpp'):
            if node.type == 'preproc_include':
                for c in node.children:
                    if c.type in ('system_lib_string', 'string_literal'):
                        imports.append(_get_text(c, source).strip('"<>'))
        elif lang in ('javascript', 'typescript', 'tsx'):
            if node.type == 'import_statement':
                for c in node.children:
                    if c.type == 'string':
                        imports.append(_get_text(c, source).strip('"\''))
        elif lang == 'go':
            if node.type == 'import_declaration':
                def find_imports(n):
                    if n.type == 'interpreted_string_literal':
                        imports.append(_get_text(n, source).strip('"'))
                    for c in n.children:
                        find_imports(c)
                find_imports(node)
        elif lang == 'rust':
            if node.type == 'use_declaration':
                for c in node.children:
                    if c.type in ('scoped_identifier', 'identifier'):
                        imports.append(_get_text(c, source))
    return imports


# ─── Cache ────────────────────────────────────────────────────────────────

@dataclass
class FileEntry:
    path: str       # relative path
    lang: str
    source: bytes | None  # Can be None for lazy loading from cache
    tree: object | None   # tree-sitter Tree; can be None for lazy loading
    symbols: list[Symbol]
    imports: list[str]


class CodeCache:
    """In-memory cache of parsed source files and extracted symbols."""

    def __init__(self):
        self.root: Path | None = None
        self.files: dict[str, FileEntry] = {}  # relpath -> FileEntry
        self._symbol_index: dict[str, list[Symbol]] = {}  # name -> [Symbol, ...]
        self._fingerprint_langs: set[str] = set()

    @property
    def is_loaded(self) -> bool:
        return self.root is not None and len(self.files) > 0

    def _fingerprint(self, root: str, skip: set[str] | None = None) -> str:
        """Compute a stable fingerprint of the scanned tree.

        Hash over sorted (relpath, size, mtime_ns) for all candidate files,
        combined with CACHE_FORMAT_VERSION, sorted(skip), and where each
        present language's grammar loads from — so installing a grammar
        invalidates a cache written while it was missing.

        Args:
            root: Root directory path
            skip: Set of directory names to skip (uses DEFAULT_SKIP if None)

        Returns:
            Hex string fingerprint
        """
        root_path = Path(root).resolve()
        skip_dirs = skip if skip is not None else DEFAULT_SKIP

        # Collect all candidate files: (relpath, size, mtime_ns)
        file_stats = []
        langs = set()

        for dirpath, dirnames, filenames in os.walk(root_path):
            # Prune directories to skip
            dirnames[:] = [d for d in dirnames
                          if not _skip_dir(d, skip_dirs) and not d.startswith('.')]

            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                ext = fp.suffix.lower()
                # Only consider files we can parse
                if ext not in EXT_TO_LANG:
                    continue

                try:
                    relpath = str(fp.relative_to(root_path))
                    stat = fp.stat()
                    file_stats.append((relpath, stat.st_size, stat.st_mtime_ns))
                    langs.add(EXT_TO_LANG[ext])
                except OSError:
                    # File disappeared or is unreadable; skip it
                    continue

        # Create hash input: sorted file stats + version + sorted skip
        hash_parts = []
        hash_parts.append(f'version:{CACHE_FORMAT_VERSION}')
        hash_parts.extend(f'{relpath}:{size}:{mtime}' for relpath, size, mtime in sorted(file_stats))
        hash_parts.extend(f'skip:{d}' for d in sorted(skip_dirs))
        hash_parts.extend(f'grammar:{lang}:{grammar_source(lang)}' for lang in sorted(langs))
        self._fingerprint_langs = langs

        hash_input = '\n'.join(hash_parts).encode('utf-8')
        return hashlib.sha256(hash_input).hexdigest()

    def scan(self, root: str, skip: set[str] | None = None, use_cache: bool = True, rebuild_cache: bool = False) -> dict:
        """Parse all recognized files under root, with optional persistent cache.

        Args:
            root: Root directory to scan
            skip: Set of directory names to skip (uses DEFAULT_SKIP if None)
            use_cache: If True, read from and write to persistent cache
            rebuild_cache: If True, ignore cache and force fresh parse

        Returns:
            Stats dict including 'loaded_from_cache' bool
        """
        self.root = Path(root).resolve()
        self.files.clear()
        self._symbol_index.clear()
        skip_dirs = skip if skip is not None else DEFAULT_SKIP
        total_bytes = 0
        errors = 0
        loaded_from_cache = False
        seen_langs = set()

        # Determine cache path and fingerprint
        cache_path = cache_path_for(str(self.root)) if use_cache else None
        fingerprint = self._fingerprint(str(self.root), skip_dirs) if use_cache else None

        # Try to load from cache
        if use_cache and not rebuild_cache and cache_path and fingerprint:
            try:
                loaded_from_cache = self._try_load_cache(cache_path, fingerprint)
            except Exception:
                # Any error loading cache: silently fall back to parse
                loaded_from_cache = False

        # If no cache hit, parse fresh
        if not loaded_from_cache:
            for dirpath, dirnames, filenames in os.walk(self.root):
                dirnames[:] = [d for d in dirnames
                               if not _skip_dir(d, skip_dirs) and not d.startswith('.')]
                for fn in sorted(filenames):
                    fp = Path(dirpath) / fn
                    lang = EXT_TO_LANG.get(fp.suffix.lower())
                    if not lang:
                        continue
                    seen_langs.add(lang)
                    relpath = str(fp.relative_to(self.root))
                    try:
                        source = fp.read_bytes()
                        total_bytes += len(source)
                        parser = _get_parser(lang)
                        if parser is None:
                            continue  # Parser not available for this language
                        tree = parser.parse(source)
                        syms = extract_symbols(tree, source, relpath, lang)
                        imps = extract_imports(tree, source, lang)
                        self.files[relpath] = FileEntry(
                            path=relpath, lang=lang, source=source,
                            tree=tree, symbols=syms, imports=imps)
                        # Index symbols
                        for sym in syms:
                            self._symbol_index.setdefault(sym.name, []).append(sym)
                            for child in sym.children:
                                self._symbol_index.setdefault(child.name, []).append(child)
                    except Exception:
                        errors += 1

            # Write cache if caching is enabled
            if use_cache and cache_path and fingerprint:
                try:
                    self._write_cache(cache_path, fingerprint)
                except Exception:
                    # Silently ignore cache write failures
                    pass

        return {
            'root': str(self.root),
            'files': len(self.files),
            'symbols': sum(len(e.symbols) for e in self.files.values()),
            'bytes': total_bytes,
            'errors': errors,
            'languages': sorted(set(e.lang for e in self.files.values())),
            'loaded_from_cache': loaded_from_cache,
            'grammar_hint': missing_grammar_hint(
                self._fingerprint_langs if loaded_from_cache else seen_langs),
        }

    def _try_load_cache(self, cache_path: Path, fingerprint: str) -> bool:
        """Try to load cache from disk.

        Args:
            cache_path: Path to cache file
            fingerprint: Expected fingerprint

        Returns:
            True if cache was loaded successfully, False otherwise.
            On any error, returns False and caller falls back to parse.
        """
        if not cache_path.exists():
            return False

        try:
            with open(cache_path, 'r') as f:
                cache_data = json.load(f)
        except (json.JSONDecodeError, OSError):
            # Bad JSON or unreadable file
            return False

        # Validate cache format
        if not isinstance(cache_data, dict):
            return False

        # Check version
        cache_version = cache_data.get('cache_format_version')
        if cache_version != CACHE_FORMAT_VERSION:
            return False

        # Check fingerprint
        cache_fingerprint = cache_data.get('fingerprint')
        if cache_fingerprint != fingerprint:
            return False

        # Load files from cache
        files_data = cache_data.get('files', {})
        if not isinstance(files_data, dict):
            return False

        try:
            for relpath, file_data in files_data.items():
                lang = file_data.get('lang')
                imports = file_data.get('imports', [])
                symbols_data = file_data.get('symbols', [])

                # Deserialize symbols
                symbols = []
                for sym_dict in symbols_data:
                    try:
                        sym = Symbol.from_dict(sym_dict)
                        symbols.append(sym)
                    except (KeyError, TypeError):
                        # Bad symbol data; fail cache load
                        return False

                # Create FileEntry with tree=None and source=None (lazy load)
                self.files[relpath] = FileEntry(
                    path=relpath,
                    lang=lang,
                    source=None,
                    tree=None,
                    symbols=symbols,
                    imports=imports,
                )

                # Index symbols
                for sym in symbols:
                    self._symbol_index.setdefault(sym.name, []).append(sym)
                    for child in sym.children:
                        self._symbol_index.setdefault(child.name, []).append(child)

            return True
        except Exception:
            return False

    def _write_cache(self, cache_path: Path, fingerprint: str) -> None:
        """Write cache to disk atomically.

        Args:
            cache_path: Path to write cache file to
            fingerprint: Fingerprint of scanned tree
        """
        # Build cache data structure
        cache_data = {
            'cache_format_version': CACHE_FORMAT_VERSION,
            'fingerprint': fingerprint,
            'files': {},
        }

        # Serialize files
        for relpath, entry in self.files.items():
            cache_data['files'][relpath] = {
                'lang': entry.lang,
                'symbols': [s.to_dict(include_children=True) for s in entry.symbols],
                'imports': entry.imports,
            }

        # Write atomically: write to temp file, then replace
        tmp_path = None
        try:
            # Use same directory as target file for atomic rename
            cache_dir = cache_path.parent
            cache_dir.mkdir(parents=True, exist_ok=True)

            # Create temp file in the same directory for atomic rename
            fd, tmp_file_path = tempfile.mkstemp(
                prefix='.treesit-',
                suffix='.tmp.json',
                dir=cache_dir,
            )
            tmp_path = Path(tmp_file_path)
            os.close(fd)  # Close the file descriptor; we'll reopen with json.dump

            with open(tmp_path, 'w') as f:
                json.dump(cache_data, f)

            # Atomic replace
            os.replace(tmp_path, cache_path)
        except Exception:
            # Clean up temp file if it exists
            if tmp_path is not None:
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except Exception:
                    pass
            raise

    def find_symbol(self, query: str, kind: str | None = None,
                    limit: int = 20) -> list[Symbol]:
        """Find symbols matching a name pattern. Supports * wildcards."""
        results = []
        if '*' in query or '?' in query:
            for name, syms in self._symbol_index.items():
                if fnmatch.fnmatch(name, query):
                    results.extend(syms)
        elif query in self._symbol_index:
            results = list(self._symbol_index[query])
        else:
            # Substring match
            q = query.lower()
            for name, syms in self._symbol_index.items():
                if q in name.lower():
                    results.extend(syms)
        if kind:
            results = [s for s in results if s.kind == kind]
        return results[:limit]

    def match_files(self, path: str) -> list[str]:
        """Relative paths matching path: exact, else whole trailing segments, else substring."""
        path = path.removeprefix('./')
        if path in self.files:
            return [path]
        return ([r for r in self.files if r.endswith('/' + path)]
                or [r for r in self.files if path in r])

    def file_symbols(self, path: str) -> list[Symbol]:
        """Get all symbols in a specific file."""
        matches = self.match_files(path)
        return self.files[matches[0]].symbols if matches else []

    def file_imports(self, path: str) -> list[str]:
        """Get imports for a file."""
        matches = self.match_files(path)
        return self.files[matches[0]].imports if matches else []

    def dir_overview(self, dirpath: str = '', depth: int = 1) -> str:
        """Get a directory overview showing files and top-level symbols."""
        lines = []
        # Normalize path
        dirpath = dirpath.strip('/')

        # Collect files and subdirs
        files_here = []
        subdirs = set()
        for relpath, entry in sorted(self.files.items()):
            if dirpath and not relpath.startswith(dirpath + '/') and relpath != dirpath:
                continue
            if not dirpath:
                rest = relpath
            else:
                rest = relpath[len(dirpath)+1:]

            parts = rest.split('/')
            if len(parts) == 1:
                files_here.append(entry)
            elif depth > 0 and len(parts) > 1:
                subdirs.add(parts[0])

        display = dirpath or str(self.root.name) if self.root else '.'
        lines.append(f"# {display}/")
        if subdirs:
            lines.append("\n## Directories")
            for sd in sorted(subdirs):
                subpath = f"{dirpath}/{sd}" if dirpath else sd
                file_count = sum(1 for r in self.files if r.startswith(subpath + '/'))
                lines.append(f"  {sd}/ ({file_count} files)")

        if files_here:
            lines.append(f"\n## Files ({len(files_here)})")
            for entry in files_here:
                fname = Path(entry.path).name
                sym_summary = ', '.join(
                    f"{s.name}({s.kind[0]})" for s in entry.symbols[:8])
                if len(entry.symbols) > 8:
                    sym_summary += f", ... +{len(entry.symbols)-8}"
                lines.append(f"  {fname}: {sym_summary}" if sym_summary else f"  {fname}")

        return '\n'.join(lines)

    def get_source_range(self, filepath: str, start_line: int, end_line: int) -> str:
        """Get source code for a line range.

        Supports lazy source loading: if entry.source is None, reads from disk.
        """
        entry = self.files.get(filepath)
        if not entry:
            matches = self.match_files(filepath)
            entry = self.files[matches[0]] if matches else None
        if not entry:
            return f"File not found: {filepath}"

        # Lazy load source if needed
        source = entry.source
        if source is None:
            try:
                if self.root:
                    src_path = self.root / entry.path
                    source = src_path.read_bytes()
                else:
                    return "Cannot load source: no root context"
            except OSError:
                return f"Cannot read source file: {entry.path}"

        lines = source.decode('utf-8', errors='replace').split('\n')
        selected = lines[start_line-1:end_line]
        return '\n'.join(f"{start_line+i:4d} | {line}" for i, line in enumerate(selected))

    def references(self, symbol_name: str, limit: int = 20) -> list[dict]:
        """Find text references to a symbol across the codebase.

        Supports lazy source loading: if entry.source is None, reads from disk.
        """
        results = []
        name_bytes = symbol_name.encode()
        for relpath, entry in self.files.items():
            # Lazy load source if needed
            source = entry.source
            if source is None:
                try:
                    if self.root:
                        src_path = self.root / entry.path
                        source = src_path.read_bytes()
                    else:
                        continue
                except OSError:
                    continue

            if name_bytes not in source:
                continue
            lines = source.decode('utf-8', errors='replace').split('\n')
            for i, line in enumerate(lines):
                if symbol_name in line:
                    results.append({
                        'file': relpath,
                        'line': i + 1,
                        'text': line.strip()[:120],
                    })
                    if len(results) >= limit:
                        return results
        return results

    def tree_overview(self) -> str:
        """High-level directory tree with symbol counts."""
        if not self.root:
            return "No codebase scanned."
        dir_stats: dict[str, dict] = {}
        for relpath, entry in self.files.items():
            dirpart = str(Path(relpath).parent)
            if dirpart == '.':
                dirpart = ''
            if dirpart not in dir_stats:
                dir_stats[dirpart] = {'files': 0, 'symbols': 0, 'langs': set()}
            dir_stats[dirpart]['files'] += 1
            dir_stats[dirpart]['symbols'] += len(entry.symbols)
            dir_stats[dirpart]['langs'].add(entry.lang)

        lines = [f"# {self.root.name}/ ({len(self.files)} files, "
                 f"{sum(len(e.symbols) for e in self.files.values())} symbols)\n"]

        for dirpath in sorted(dir_stats.keys()):
            stats = dir_stats[dirpath]
            indent = '  ' * dirpath.count('/') if dirpath else ''
            dirname = Path(dirpath).name if dirpath else '.'
            langs = ','.join(sorted(stats['langs']))
            lines.append(f"{indent}{dirname}/ — {stats['files']} files, "
                         f"{stats['symbols']} symbols [{langs}]")

        return '\n'.join(lines)


# Singleton for CLI/MCP use
cache = CodeCache()

"""Regressions found by running the documented treesit.py commands."""
import os
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / 'scripts' / 'treesit.py'


def run(tmp_path, *args):
    env = dict(os.environ, TREESIT_CACHE_DIR=str(tmp_path / 'cache'),
               PYTHONDONTWRITEBYTECODE='1')
    return subprocess.run([sys.executable, str(CLI), *map(str, args)],
                          capture_output=True, text=True, env=env)


def make(tmp_path, files):
    repo = tmp_path / 'repo'
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
    return repo


def test_skip_adds_to_default_skips(tmp_path):
    repo = make(tmp_path, {'node_modules/d.py': 'def vendored():\n    pass\n',
                           'gen/g.py': 'def generated():\n    pass\n',
                           'a.py': 'def mine():\n    pass\n'})
    out = run(tmp_path, repo, '--skip', 'gen').stdout
    assert 'mine' in out
    assert 'vendored' not in out and 'generated' not in out


def test_file_queries_prefer_the_whole_filename(tmp_path):
    repo = make(tmp_path, {'myutil.py': 'import os\ndef wrong():\n    pass\n',
                           'z/util.py': 'import sys\ndef right():\n    pass\n'})
    out = run(tmp_path, repo, '--no-tree', 'symbols:util.py', 'imports:util.py').stdout
    assert 'right' in out and 'sys' in out
    assert 'wrong' not in out and 'os' not in out.split()


def test_source_file_filter_searches_every_definition(tmp_path):
    repo = make(tmp_path, {f'p{i}/m{i}.py': f'def run():\n    return {i}\n' for i in range(8)})
    for i in range(8):
        out = run(tmp_path, repo, '--no-tree', f'source:run:p{i}/m{i}.py').stdout
        assert f'return {i}' in out, out


def test_dot_relative_dir_and_path(tmp_path):
    repo = make(tmp_path, {'z/util.py': 'def right():\n    pass\n'})
    for args in (['--no-tree', 'dir:.'], ['--no-tree', 'dir:./z'], ['--path', './z'], ['--path', '.']):
        out = run(tmp_path, repo, *args).stdout
        assert 'right' in out or 'z/ (1 files)' in out, (args, out)


def test_repo_that_is_not_a_directory_is_an_error(tmp_path):
    repo = make(tmp_path, {'a.py': 'x = 1\n'})
    for bad in (tmp_path / 'missing', repo / 'a.py'):
        result = run(tmp_path, bad)
        assert result.returncode != 0
        assert 'not a directory' in result.stderr


def test_qualified_refs_and_empty_kind_limit_do_not_crash(tmp_path):
    repo = make(tmp_path, {'a.rs': 'fn f() { Foo::new(); }\n', 'b.py': 'def run():\n    pass\n'})
    result = run(tmp_path, repo, '--no-tree', 'refs:Foo::new', 'refs:Foo::new:5', 'find:run:function:')
    assert result.returncode == 0, result.stderr
    assert result.stdout.count('a.rs:1') == 2
    assert 'b.py:run' in result.stdout


def test_go_generic_receiver_methods_stay_with_their_type(tmp_path):
    repo = make(tmp_path, {'a.go': 'package m\n\ntype Stack[T any] struct{}\n\n'
                                   'func (s *Stack[T]) Push(v T) {}\n\n'
                                   'func (s Stack[T]) Len() int { return 0 }\n'})
    out = run(tmp_path, repo, '--no-tree', '--detail=full', 'symbols:a.go').stdout
    assert 'Push' in out and 'Len' in out
    assert 'T (type)' not in out


def test_typescript_and_java_type_declarations_are_found(tmp_path):
    repo = make(tmp_path, {'a.ts': 'export enum Color { Red }\nexport type UserId = string;\n',
                           'B.java': 'public enum Shade { A }\nrecord Point(int x) {}\n'})
    for name in ('Color', 'UserId', 'Shade', 'Point'):
        out = run(tmp_path, repo, '--no-tree', f'find:{name}').stdout
        assert f':{name} (' in out, out

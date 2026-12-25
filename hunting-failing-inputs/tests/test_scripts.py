import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / 'scripts'


def run(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


def test_setup_line_pins_a_language_pack_that_has_get_parser():
    # 2.x dropped get_parser, which list_traps.py and wgsl_guard.py import.
    for f in ('SKILL.md', 'README.md', 'scripts/list_traps.py', 'scripts/wgsl_guard.py'):
        for line in (SKILL / f).read_text(encoding='utf-8').splitlines():
            if 'pip install' in line and 'tree-sitter-language-pack' in line:
                assert 'tree-sitter-language-pack<2' in line, (f, line)


@pytest.mark.parametrize('name,code,kinds', [
    ('a.py', 'def f(x, d):\n    x /= d\n    x //= d\n    x %= d\n', ['divide'] * 3),
    ('a.js', 'function f(x, d) { x /= d; x %= d; }\n', ['divide'] * 2),
    ('a.c', 'void f(int x, int d) { x /= d; x %= d; x <<= d; x >>= d; }\n',
     ['divide'] * 2 + ['shift'] * 2),
    ('a.go', 'package p\nfunc f(x, d int) { x /= d; x %= d }\n', ['divide'] * 2),
    ('a.wgsl', 'fn f(d: u32) { var x = 1u; x /= d; x %= d; }\n', ['divide'] * 2),
])
def test_compound_assignment_traps_are_listed(tmp_path, name, code, kinds):
    f = tmp_path / name
    f.write_text(code)
    out = run('list_traps.py', f).stdout
    assert [line.split('\t')[1] for line in out.splitlines()] == kinds


def test_source_line_survives_a_form_feed(tmp_path):
    f = tmp_path / 'é x.py'
    f.write_text('def f(a):\n\x0c\n    return a[1]\n', encoding='utf-8')
    out = run('list_traps.py', f).stdout
    assert out.rstrip('\n').split('\t')[-1] == 'return a[1]'


def test_oob_binding_is_free_when_binding_precedes_group(tmp_path):
    src = tmp_path / 'k.wgsl'
    src.write_text('@binding(0) @group(0) var<storage, read_write> a: array<u32>;\n'
                   '@compute @workgroup_size(1) fn main(@builtin(global_invocation_id) g: vec3<u32>) {\n'
                   '  a[g.x] = 1u;\n}\n')
    p = run('wgsl_guard.py', src, tmp_path / 'out.wgsl')
    assert p.returncode == 0, p.stderr
    assert re.search(r'# _oob at @group\(0\) @binding\(1\)', p.stdout), p.stdout


def test_wgsl_guard_missing_input_is_exit_2(tmp_path):
    p = run('wgsl_guard.py', tmp_path / 'nope.wgsl', tmp_path / 'out.wgsl')
    assert p.returncode == 2
    assert 'Traceback' not in p.stderr


@pytest.mark.parametrize('op', ['<<=', '>>='])
def test_wgsl_guard_accepts_compound_shift(tmp_path, op):
    body = ('var<private> a: array<u32, 4>;\n'
            f'fn f(i: u32) {{ a[i] {op} 1u; var x = 1u; x {op} a[i]; }}\n')
    src = tmp_path / 'k.wgsl'
    src.write_text(body)
    p = run('wgsl_guard.py', src, tmp_path / 'out.wgsl')
    assert p.returncode == 0, p.stderr
    out = (tmp_path / 'out.wgsl').read_text()
    assert f'a[_bc(u32(i), u32(4), 0u)] {op} 1u; var x = 1u; x {op} a[_bc(u32(i), u32(4), 1u)];' in out


@pytest.mark.parametrize('stmt', ['m[i][j] = 1.0;', 'let v = m[i][j];', 'm[i][j] += 1.0;'])
def test_wgsl_guard_checks_every_level_of_a_nested_array(tmp_path, stmt):
    src = tmp_path / 'k.wgsl'
    src.write_text('var<private> m: array<array<f32, 4>, 3>;\n'
                   f'fn f(i: u32, j: u32) {{ {stmt} }}\n')
    p = run('wgsl_guard.py', src, tmp_path / 'out.wgsl')
    assert p.returncode == 0, p.stderr
    out = (tmp_path / 'out.wgsl').read_text()
    assert re.search(r'm\[_bc\(u32\(i\), u32\(3\), \du\)\]\[_bc\(u32\(j\), u32\(4\), \du\)\]', out), out

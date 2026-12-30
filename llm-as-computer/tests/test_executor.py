"""Both backends against WASM i32 results. Mojo tests skip when mojo is not on PATH."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

import programs as P  # noqa: E402
import runner as R  # noqa: E402
from isa_lite import program  # noqa: E402

M = 0xFFFFFFFF
NEG1 = [("PUSH", 0), ("PUSH", 1), ("SUB",)]  # a computed -1


@pytest.fixture(scope="session")
def mojo_bin(tmp_path_factory):
    if not shutil.which("mojo"):
        pytest.skip("mojo not installed")
    out = tmp_path_factory.mktemp("mojo") / "percepta_exec"
    r = subprocess.run(
        ["mojo", "build", str(SRC / "executor.mojo"), "-o", str(out)],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return str(out)


@pytest.fixture(params=["python", "mojo"])
def backend(request, monkeypatch):
    if request.param == "mojo":
        monkeypatch.setattr(R, "MOJO_BIN", request.getfixturevalue("mojo_bin"))
    else:
        monkeypatch.setattr(R, "MOJO_BIN", "/nonexistent")
    return request.param


def result(*instrs):
    return R.execute(program(*instrs, ("HALT",)))[0] & M


def test_generators(backend):
    cases = [
        P.make_gcd(48, 18), P.make_native_divmod(3, -10), P.make_native_remainder(3, -10),
        P.make_native_max(48, 18), P.make_popcount_loop(7), P.make_select_max(48, 18),
        P.make_native_clamp(-5, 0, 9), P.make_log2_floor(8), P.make_native_abs_unary(-5),
        P.make_native_neg(8), P.make_native_clz(1), P.make_native_ctz(8),
    ]
    cases += [P.make_compare_binary(op, a, b) for op in range(19, 29) for a, b in ((3, 5), (5, 5), (-1, 1))]
    cases += [P.make_bitwise_binary(op, -8, 3) for op in range(29, 37)]
    for prog, expected in cases:
        assert R.execute(prog)[0] & M == expected & M, prog


@pytest.mark.parametrize("tail,expected", [
    ([("PUSH", 0), ("LT_S",)], 1),
    ([("PUSH", 0), ("GT_U",)], 1),
    ([("PUSH", -1), ("EQ",)], 1),
    ([("PUSH", 1), ("DIV_S",)], M),
    ([("PUSH", 2), ("REM_S",)], M),
    ([("ABS",)], 1),
])
def test_signedness_of_computed_negatives(backend, tail, expected):
    assert result(*NEG1, *tail) == expected


def test_unsigned_ops_on_pushed_negative(backend):
    assert result(("PUSH", -1), ("PUSH", 1), ("LT_U",)) == 0
    assert result(("PUSH", -2), ("PUSH", 2), ("DIV_U",)) == 0x7FFFFFFF
    assert P.make_compare_binary(22, -1, 1)[1] == 0  # LT_U expected value


def test_locals_memory_and_call(backend):
    assert result(("PUSH", 8), ("PUSH", 300), ("I32.STORE",), ("PUSH", 8), ("I32.LOAD",)) == 300
    assert result(("PUSH", 7), ("LOCAL.SET", 0), ("LOCAL.GET", 0)) == 7
    # the callee writes a higher local index than the caller has used
    prog = program(
        ("PUSH", 11), ("LOCAL.SET", 5), ("CALL", 6), ("POP",), ("LOCAL.GET", 5), ("HALT",),
        ("PUSH", 99), ("LOCAL.SET", 4), ("PUSH", 0), ("RETURN",),
    )
    assert R.execute(prog)[0] == 11


def test_empty_program(backend):
    assert R.execute([])[0] == 0


def test_benchmark_reports_timing(backend):
    assert "Benchmark:" in R.run(P.make_fibonacci(10), benchmark=True, repeat=5)


def test_setup_falls_back_when_installer_is_missing(monkeypatch):
    def missing(*a, **k):
        raise FileNotFoundError("uv")

    monkeypatch.setattr(R, "MOJO_BIN", "/nonexistent")
    monkeypatch.setattr(R.subprocess, "run", missing)
    assert R.setup() == (None, "python")

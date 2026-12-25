"""Journal keys: stable across processes, changed when the task body changes."""
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

PROG = '''
import sys
sys.path.insert(0, sys.argv[1])
from flowing import task, compute_step_key

@task
def t():
    return sum(x for x in [1, 2] if str(x) in {"1", "2", "3", "4", "5"})

print(compute_step_key(t, []))
'''


def _key(seed):
    return subprocess.run([sys.executable, "-c", PROG, str(SCRIPTS)], capture_output=True,
                          text=True, check=True, env={"PYTHONHASHSEED": str(seed)}).stdout


def test_key_is_stable_across_processes():
    assert len({_key(s) for s in range(4)}) == 1


def test_key_changes_when_called_function_changes():
    sys.path.insert(0, str(SCRIPTS))
    from flowing import _fn_fingerprint
    ns = {}
    exec("def a(): return min([1, 2])\ndef b(): return max([1, 2])", ns)
    assert _fn_fingerprint(ns["a"]) != _fn_fingerprint(ns["b"])

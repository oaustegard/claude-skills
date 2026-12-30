"""Runner for the LLM-as-Computer compiled transformer stack machine.

Handles: Mojo installation, compilation, program execution, trace formatting.
Falls back to a pure-Python executor if Mojo is unavailable.
"""

import os
import subprocess
import sys
import time

# Add this directory to path for imports
sys.path.insert(0, os.path.dirname(__file__))

from isa_lite import OP_NAMES

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
MOJO_SRC = os.path.join(SKILL_DIR, "executor.mojo")
MOJO_BIN = os.path.join(SKILL_DIR, "percepta_exec")


def _instrs_to_tokens(prog):
    """Convert List[Instruction] → space-separated 'op arg op arg ...' string."""
    parts = []
    for instr in prog:
        parts.append(str(instr.op))
        parts.append(str(instr.arg))
    return " ".join(parts)


# ─── Setup ────────────────────────────────────────────────────────

def ensure_mojo():
    """Install Mojo if not present. Returns True if available."""
    try:
        r = subprocess.run(["mojo", "--version"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    
    print("Installing Mojo (~20s)...")
    # Slim install: modular --no-deps gets compiler binary without ML serving deps
    # Then mojo + max for entry points and base stdlib
    r = subprocess.run(
        ["uv", "pip", "install", "--system", "--break-system-packages",
         "modular", "--no-deps"],
        capture_output=True, text=True, timeout=120
    )
    if r.returncode != 0:
        print(f"Mojo install failed (modular): {r.stderr[-200:]}")
        return False
    
    r = subprocess.run(
        ["uv", "pip", "install", "--system", "--break-system-packages",
         "mojo", "max"],
        capture_output=True, text=True, timeout=120
    )
    if r.returncode != 0:
        print(f"Mojo install failed (mojo+max): {r.stderr[-200:]}")
        return False
    
    try:
        r = subprocess.run(["mojo", "--version"], capture_output=True, text=True, timeout=5)
        print(f"Mojo installed: {r.stdout.strip()}")
        return True
    except Exception:
        return False


def compile_mojo():
    """Compile executor.mojo → binary. Returns path or None."""
    if os.path.exists(MOJO_BIN):
        return MOJO_BIN
    
    if not os.path.exists(MOJO_SRC):
        print(f"Mojo source not found: {MOJO_SRC}")
        return None
    
    print("Compiling Mojo executor (~6s)...")
    r = subprocess.run(
        ["mojo", "build", MOJO_SRC, "-o", MOJO_BIN],
        capture_output=True, text=True, timeout=60
    )
    if r.returncode != 0:
        print(f"Compilation failed: {r.stderr[-300:]}")
        return None
    
    print(f"Compiled: {MOJO_BIN}")
    return MOJO_BIN


def setup():
    """Full setup: install Mojo + compile. Returns (binary_path, backend_name)."""
    if os.path.exists(MOJO_BIN):
        return MOJO_BIN, "mojo"
    try:
        if ensure_mojo():
            path = compile_mojo()
            if path:
                return path, "mojo"
    except (OSError, subprocess.TimeoutExpired) as e:  # no uv/mojo, or too slow
        print(f"Mojo setup failed: {e}")
    return None, "python"


# ─── Execution ────────────────────────────────────────────────────

def _run_mojo(prog, max_steps=5000000, repeat=0):
    """Execute via Mojo binary. Returns (output_lines, elapsed_ns)."""
    token_str = _instrs_to_tokens(prog)
    
    if repeat > 0:
        cmd = [MOJO_BIN, "--repeat", str(repeat), "--max-steps", str(max_steps)] + token_str.split()
    else:
        cmd = [MOJO_BIN, "--max-steps", str(max_steps)] + token_str.split()
    
    timeout = max(30, max_steps // 100000)  # scale timeout with step count
    t0 = time.perf_counter_ns()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    elapsed = time.perf_counter_ns() - t0
    
    if r.returncode != 0:
        raise RuntimeError(f"Mojo executor failed: {r.stderr[:200]}")
    
    return r.stdout.strip().split("\n"), elapsed


def _run_python(prog, max_steps=5000000):
    """Pure Python fallback executor (no deps beyond stdlib)."""
    # Minimal stack machine - same semantics as Mojo executor
    import operator

    import isa_lite as I

    def u32(v):
        return v & I.MASK32

    def s32(v):
        return (u32(v) ^ 0x80000000) - 0x80000000

    binary = {
        I.OP_ADD: lambda b, a: u32(b + a),
        I.OP_SUB: lambda b, a: u32(b - a),
        I.OP_MUL: lambda b, a: u32(b * a),
        I.OP_DIV_S: lambda b, a: u32(I._trunc_div(s32(b), s32(a))),
        I.OP_DIV_U: lambda b, a: u32(b) // u32(a),
        I.OP_REM_S: lambda b, a: u32(I._trunc_rem(s32(b), s32(a))),
        I.OP_REM_U: lambda b, a: u32(b) % u32(a),
        I.OP_AND: lambda b, a: u32(b) & u32(a),
        I.OP_OR: lambda b, a: u32(b) | u32(a),
        I.OP_XOR: lambda b, a: u32(b) ^ u32(a),
        I.OP_SHL: lambda b, a: u32(u32(b) << (a & 31)),
        I.OP_SHR_S: I._shr_s,
        I.OP_SHR_U: I._shr_u,
        I.OP_ROTL: I._rotl32,
        I.OP_ROTR: I._rotr32,
    }
    for name, fn, view in (
        ("EQ", operator.eq, u32), ("NE", operator.ne, u32),
        ("LT_S", operator.lt, s32), ("LT_U", operator.lt, u32),
        ("GT_S", operator.gt, s32), ("GT_U", operator.gt, u32),
        ("LE_S", operator.le, s32), ("LE_U", operator.le, u32),
        ("GE_S", operator.ge, s32), ("GE_U", operator.ge, u32),
    ):
        binary[I._NAME_TO_OP[name]] = lambda b, a, fn=fn, view=view: int(fn(view(b), view(a)))
    unary = {
        I.OP_EQZ: lambda a: int(a == 0),
        I.OP_CLZ: I._clz32,
        I.OP_CTZ: I._ctz32,
        I.OP_POPCNT: I._popcnt32,
        I.OP_ABS: lambda a: u32(abs(s32(a))),
        I.OP_NEG: lambda a: u32(-a),
    }
    # load: (mask, signed); store: mask
    loads = {
        I.OP_I32_LOAD: (None, False),
        I.OP_I32_LOAD8_U: (0xFF, False), I.OP_I32_LOAD8_S: (0xFF, True),
        I.OP_I32_LOAD16_U: (0xFFFF, False), I.OP_I32_LOAD16_S: (0xFFFF, True),
    }
    stores = {I.OP_I32_STORE: None, I.OP_I32_STORE8: 0xFF, I.OP_I32_STORE16: 0xFFFF}

    stack, local, heap, frames = {}, {}, {}, []
    sp = ip = base = 0
    lines = []

    def peek(depth=0):
        return stack.get(sp - depth, 0)

    for _step in range(max_steps):
        if ip >= len(prog):
            break
        instr = prog[ip]
        op, arg = instr.op, instr.arg
        next_ip = ip + 1

        if op == I.OP_PUSH:
            sp += 1; stack[sp] = arg
        elif op == I.OP_POP:
            sp -= 1
        elif op in (I.OP_DUP, I.OP_OVER):
            v = peek(op == I.OP_OVER); sp += 1; stack[sp] = v
        elif op == I.OP_SWAP:
            stack[sp], stack[sp-1] = peek(1), peek()
        elif op == I.OP_ROT:
            stack[sp], stack[sp-1], stack[sp-2] = peek(2), peek(), peek(1)
        elif op == I.OP_HALT:
            top = peek() if sp > 0 else 0
            lines.append(f"{op} {arg} {sp} {top}")
            return lines, top
        elif op in binary:
            a, b = peek(), peek(1)
            if a == 0 and op in (I.OP_DIV_S, I.OP_DIV_U, I.OP_REM_S, I.OP_REM_U):
                lines.append(f"{I.OP_TRAP} 0 {sp} 0")
                return lines, 0
            sp -= 1; stack[sp] = binary[op](b, a)
        elif op in unary:
            stack[sp] = unary[op](peek())
        elif op == I.OP_SELECT:
            v = peek(2) if peek() != 0 else peek(1)
            sp -= 2; stack[sp] = v
        elif op == I.OP_LOCAL_GET:
            sp += 1; stack[sp] = local.get(base + arg, 0)
        elif op == I.OP_LOCAL_SET:
            local[base + arg] = peek(); sp -= 1
        elif op == I.OP_LOCAL_TEE:
            local[base + arg] = peek()
        elif op in loads:
            mask, signed = loads[op]
            v = heap.get(peek(), 0)
            if mask is not None:
                v &= mask
                if signed and v > mask >> 1:
                    v -= mask + 1
            stack[sp] = v
        elif op in stores:
            mask = stores[op]
            heap[peek(1)] = peek() if mask is None else peek() & mask
            sp -= 2
        elif op == I.OP_CALL:
            frames.append((ip + 1, sp, base))
            base = max(local, default=-1) + 1
            next_ip = arg
        elif op == I.OP_RETURN:
            if not frames:
                lines.append(f"{I.OP_TRAP} 0 {sp} 0")
                return lines, 0
            v = peek()
            next_ip, saved_sp, base = frames.pop()
            sp = saved_sp + 1; stack[sp] = v
        elif op in (I.OP_JZ, I.OP_JNZ):
            cond = peek(); sp -= 1
            if (cond == 0) == (op == I.OP_JZ):
                next_ip = arg

        top = peek() if sp > 0 else 0
        lines.append(f"{op} {arg} {sp} {top}")
        ip = next_ip

    return lines, stack.get(sp, 0) if sp > 0 else 0


def execute(prog, max_steps=5000000, verbose=True, benchmark_repeat=0):
    """Execute a program. Returns (result, trace_lines, backend, timing_info).
    
    Args:
        prog: List[Instruction] or (List[Instruction], expected) tuple
        max_steps: execution limit
        verbose: whether to collect trace
        benchmark_repeat: if >0, run N times and report median timing
    """
    prog = _unpack(prog)
    backend = "mojo" if os.path.exists(MOJO_BIN) else "python"
    if not prog:  # the Mojo binary would wait on stdin for a program
        return 0, [], backend, {"wall_ns": 0}
    
    if backend == "mojo":
        if benchmark_repeat > 0:
            lines, wall_ns = _run_mojo(prog, max_steps, repeat=benchmark_repeat)
            # Parse TIMING_NS from output
            for line in lines:
                if line.startswith("TIMING_NS:"):
                    median_ns = int(line.split(":")[1].strip())
                    return None, [], "mojo", {"median_ns": median_ns, "repeat": benchmark_repeat}
        
        lines, wall_ns = _run_mojo(prog, max_steps)
        # Last line is "RESULT: N"
        result = None
        trace_lines = []
        for line in lines:
            if line.startswith("RESULT:"):
                result = int(line.split(":")[1].strip())
            else:
                trace_lines.append(line)
        return result, trace_lines, "mojo", {"wall_ns": wall_ns}
    else:
        if benchmark_repeat > 0:
            samples = []
            for _ in range(benchmark_repeat):
                t0 = time.perf_counter_ns()
                _run_python(prog, max_steps)
                samples.append(time.perf_counter_ns() - t0)
            median_ns = sorted(samples)[len(samples) // 2]
            return None, [], "python", {"median_ns": median_ns, "repeat": benchmark_repeat}
        t0 = time.perf_counter_ns()
        lines, result = _run_python(prog, max_steps)
        elapsed = time.perf_counter_ns() - t0
        return result, lines, "python", {"wall_ns": elapsed}


# ─── Formatting ───────────────────────────────────────────────────

def format_trace(prog, trace_lines, result, backend, timing):
    """Format execution output for display."""
    out = []
    out.append(f"Program: {len(prog)} instructions | Backend: {backend}")
    
    if "median_ns" in timing:
        ns = timing["median_ns"]
        steps = len(trace_lines) if trace_lines else _count_steps(prog)
        out.append(f"Benchmark: {ns/1000:.2f} µs/exec ({timing['repeat']} runs)")
        if steps > 0:
            out.append(f"Throughput: {steps * 1e9 / ns:,.0f} steps/s")
        return "\n".join(out)
    
    # Show program listing
    out.append("")
    out.append("Instructions:")
    for i, instr in enumerate(prog):
        out.append(f"  {i:3d}: {instr}")
    
    # Show trace (abbreviated if long)
    if trace_lines:
        n = len(trace_lines)
        out.append(f"\nExecution trace ({n} steps):")
        out.append(f"{'Step':>5}  {'Op':<12} {'SP':>3}  {'Top':>8}")
        out.append("-" * 35)
        
        show_lines = trace_lines
        truncated = False
        if n > 40:
            show_lines = trace_lines[:15] + trace_lines[-10:]
            truncated = True
        
        step_i = 0
        for i, line in enumerate(show_lines):
            if truncated and i == 15:
                out.append(f"  ... ({n - 25} steps omitted) ...")
                step_i = n - 10
            parts = line.strip().split()
            if len(parts) >= 4:
                op_num, arg, sp, top = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
                name = OP_NAMES.get(op_num, f"?{op_num}")
                if op_num in (1, 7, 8, 43, 44, 45, 54):  # ops with args
                    instr_str = f"{name} {arg}"
                else:
                    instr_str = name
                out.append(f"{step_i:5d}  {instr_str:<12} {sp:3d}  {top:8d}")
            step_i += 1
    
    if result is not None:
        out.append(f"\n→ Result: {result}")
    
    if "wall_ns" in timing:
        out.append(f"  Wall time: {timing['wall_ns']/1e6:.1f} ms")
    
    return "\n".join(out)


def _count_steps(prog):
    """Estimate step count by running silently."""
    try:
        _, lines, _, _ = execute(prog, verbose=False)
        return len(lines)
    except Exception:
        return 0


# ─── High-level API ───────────────────────────────────────────────

def _unpack(prog):
    """Handle both List[Instruction] and (List[Instruction], expected) tuples."""
    if isinstance(prog, tuple) and len(prog) == 2 and isinstance(prog[0], list):
        return prog[0]
    return prog


def run(prog, benchmark=False, repeat=200):
    """Execute and format a program. Returns formatted string.
    
    Args:
        prog: List[Instruction], or (List[Instruction], expected) tuple
        benchmark: if True, run timing benchmark
        repeat: number of benchmark iterations
    """
    prog = _unpack(prog)
    if benchmark:
        result, lines, backend, timing = execute(prog, benchmark_repeat=repeat)
    else:
        result, lines, backend, timing = execute(prog)
    
    return format_trace(prog, lines, result, backend, timing)


def demo():
    """Run a demo showing the concept: fibonacci via compiled transformer attention."""
    from programs import make_fibonacci
    
    print("=" * 60)
    print("LLM-as-Computer: Compiled Transformer Stack Machine")
    print("=" * 60)
    print()
    print("Every instruction fetch and stack read is a parabolic")
    print("attention head: dot-product → argmax → value extraction.")
    print("The transformer's weights ARE the interpreter.")
    print()
    
    prog, expected = make_fibonacci(10)
    output = run(prog)
    print(output)
    
    backend = "mojo" if os.path.exists(MOJO_BIN) else "python"
    if backend == "mojo":
        print("\n--- Benchmark ---")
        bench = run(prog, benchmark=True)
        print(bench)


if __name__ == "__main__":
    demo()

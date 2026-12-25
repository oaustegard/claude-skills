#!/usr/bin/env python3
"""Check that a minified shader or a compiled scene is right, not just smaller.

    verify.py minify SHADER.wgsl [--dispatch X,Y,Z] [--no-aliases]
        naga-validates the minified output, compiles original and output in Chromium
        (Tint), and runs every compute entry point that needs only buffers on random
        inputs, original twice and minified once, comparing buffers byte for byte.
    verify.py glsl SHADER.glsl [--size 256] [--times 0,1.7] [--backend auto|naga|glslang]
        converts GLSL to WGSL; Shadertoy code is rendered by Chromium's WebGL2 as the
        reference and by the converted WGSL on WebGPU, at each time, and the minified
        WGSL must draw the same pixels as the unminified; other GLSL is validated
        (naga) and compiled (Tint), original WGSL and minified.
    verify.py svg DRAWING.svg [--size 256]
        renders the compiled shader and Chromium's own SVG rendering at the same size
        and reports mean error, PSNR and ink ratio; also checks minified == unminified.

Exits 1 on any failure. Needs node + Playwright Chromium for the GPU steps; naga is
optional (`cargo install naga-cli`) and reported as skipped when absent.
"""
from __future__ import annotations

import argparse
import base64
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np                                   # noqa: E402
from forge.ast import Decl, Fn                        # noqa: E402
from forge.gpu import image, over_white, run_jobs     # noqa: E402
from forge.minify import Options, minify              # noqa: E402
from forge.reflect import bindings, buffer_type       # noqa: E402
from forge.scope import is_entry                      # noqa: E402
from forge.wgsl import parse                          # noqa: E402

failures: list[str] = []


def report(name: str, ok: bool | None, detail: str = "") -> None:
    tag = {True: "ok  ", False: "FAIL", None: "skip"}[ok]
    print(f"{tag} {name} {detail}".rstrip())
    if ok is False:
        failures.append(name)


def naga_check(src: str) -> bool | None:
    exe = shutil.which("naga")
    if not exe:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".wgsl", delete=False) as fh:
        fh.write(src)
    r = subprocess.run([exe, fh.name], capture_output=True, text=True)
    Path(fh.name).unlink()
    if r.returncode:
        print(r.stderr[:1500])
    return r.returncode == 0


def cmd_minify(a: argparse.Namespace) -> None:
    src = Path(a.file).read_text()
    out = minify(src, Options(type_aliases=not a.no_aliases))
    print(f"size {len(src)} -> {len(out)} bytes ({len(out) / max(len(src), 1):.1%})")
    report("naga validates output", naga_check(out))
    m = parse(src)
    jobs = [{"id": "o", "kind": "compile", "wgsl": src}, {"id": "m", "kind": "compile", "wgsl": out}]
    entries = [d.name for d in m.decls if isinstance(d, Fn) and is_entry(d)
               and any(x.name == "compute" for x in d.attrs)]
    runnable = []
    disp = [4, 1, 1]
    if entries:
        try:
            bs, lay = bindings(m)
            if all(buffer_type(d) for _, _, d in bs):
                rng = np.random.default_rng(1)
                binds = [{"group": g, "binding": b, "type": buffer_type(d),
                          "data": base64.b64encode(lay.fill(d.type, rng)).decode()} for g, b, d in bs]
                consts = {}
                for d in m.decls:
                    if isinstance(d, Decl) and d.kind == "override" and d.init is None:
                        ids = [x.args[0].text.rstrip("iu") for x in d.attrs if x.name == "id" and x.args]
                        consts[ids[0] if ids else d.name] = 1
                disp = [int(v) for v in a.dispatch.split(",")] + [1, 1]
                disp = disp[:3]
                for e in entries:
                    for tag, code in (("o1", src), ("o2", src), ("m", out)):
                        jobs.append({"id": f"{e}|{tag}", "kind": "compute", "wgsl": code, "entry": e,
                                     "dispatch": disp, "bindings": binds, "constants": consts})
                    runnable.append(e)
            else:
                report("compute differential", None, "(textures or samplers bound)")
        except ValueError as ex:
            report("compute differential", None, f"({ex})")
    res = run_jobs(jobs)
    o, mm = res["o"], res["m"]
    if not o["ok"]:
        report("Tint compiles original", None, f"(original fails too: {o.get('error', '')[:200]})")
        report("Tint compiles output", mm["ok"] or None, mm.get("error", "")[:200])
    else:
        report("Tint compiles output", mm["ok"], mm.get("error", "")[:300])
    for e in runnable:
        r1, r2, rm = res[f"{e}|o1"], res[f"{e}|o2"], res[f"{e}|m"]
        if not (r1["ok"] and rm["ok"]):
            report(f"compute {e}", None, f"(could not run: {(r1.get('error') or rm.get('error') or '')[:200]})")
        elif r1["buffers"] != r2["buffers"]:
            report(f"compute {e}", None, "(original disagrees with itself: a race, often a dispatch "
                                         "shape the shader does not expect; pass --dispatch)")
        else:
            same = r1["buffers"] == rm["buffers"]
            hint = ""
            if not same and disp[1:] != [1, 1]:
                hint = ("(dispatch is not 1-D: if the shader indexes by id.x alone, invocations race "
                        "on the same element and the result is order-dependent; rerun with the "
                        "dispatch shape the host really uses)")
            report(f"compute {e} bit-identical", same, hint)
    if a.out:
        Path(a.out).write_text(out)


def strip_unsupported(svg_text: str) -> str:
    """The SVG without what the compiler drops (text, images, masks, clips, filters,
    animations), so a score measures what was compiled, not what was skipped."""
    import xml.etree.ElementTree as ET
    from forge.svg import _UNSUPPORTED, _tag
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = ET.fromstring(svg_text)
    drop = _UNSUPPORTED | {"animate", "animateTransform", "animateMotion", "set"}
    for parent in list(root.iter()):
        for c in list(parent):
            if _tag(c) in drop:
                parent.remove(c)
        for attr in ("mask", "clip-path", "filter"):
            parent.attrib.pop(attr, None)
        if _tag(parent) == "style" and parent.text:
            parent.text = parent.text.replace("animation", "-x-animation")
    return ET.tostring(root, encoding="unicode")


def cmd_svg(a: argparse.Namespace) -> None:
    import time
    from forge.svg import read_svg
    text = Path(a.file).read_text()
    t0 = time.time()
    scene = read_svg(text)
    for w in scene.warnings:
        print(f"warning: {w}")
    src = scene.compile()
    data = scene.data_buffer
    compile_s = time.time() - t0
    mini = minify(src)
    extra = f" + {len(data)} B path data in a storage buffer" if data is not None else ""
    print(f"svg {len(text)} B -> wgsl {len(src)} B -> minified {len(mini)} B{extra} "
          f"({len(scene.shapes)} shapes, compiled in {compile_s:.1f} s)")
    report("naga validates minified", naga_check(mini))
    w = a.size
    h = max(1, round(w * scene.viewbox[3] / scene.viewbox[2]))
    storage = base64.b64encode(data).decode() if data is not None else None
    jobs = [{"id": "r", "kind": "svg", "svg": text, "width": w, "height": h},
            {"id": "s", "kind": "render", "wgsl": src, "width": w, "height": h, "storage": storage},
            {"id": "m", "kind": "render", "wgsl": mini, "width": w, "height": h, "storage": storage}]
    if scene.warnings:
        jobs.append({"id": "rs", "kind": "svg", "svg": strip_unsupported(text), "width": w, "height": h})
    res = run_jobs(jobs)
    for k in [j["id"] for j in jobs]:
        if not res[k]["ok"]:
            report(f"render {k}", False, res[k].get("error", ""))
            return
    print(f"GPU: shader compile {res['s'].get('compile_ms', 0):.0f} ms, draw {res['s'].get('draw_ms', 0):.0f} ms "
          f"(SwiftShader, CPU: not real-GPU timings)")
    got = over_white(image(res["s"], w, h), True)

    def score(ref, label):
        d = np.abs(ref - got)
        mse = float((d ** 2).mean())
        psnr = 10 * np.log10(255 ** 2 / mse) if mse else 99.0
        ink = float((255 - got).sum() / max((255 - ref).sum(), 1e-9))
        print(f"vs {label} at {w}x{h}: mean error {d.mean():.2f}/255, PSNR {psnr:.1f} dB, ink ratio {ink:.4f}")
        return d, ink
    d, ink = score(over_white(image(res["r"], w, h), False), "Chromium")
    ref = over_white(image(res["r"], w, h), False)
    if "rs" in res:
        ref = over_white(image(res["rs"], w, h), False)
        d, ink = score(ref, "Chromium without the dropped features")
    report("geometry matches (ink ratio within 3%)", abs(ink - 1) < 0.03)
    report("minified renders identically", res["s"]["rgba"] == res["m"]["rgba"])
    if a.png:
        from forge.gpu import save_png
        save_png(a.png, np.concatenate([ref, got, np.clip(d * 4, 0, 255)], axis=1))
        print(f"side-by-side (reference | shader | difference x4): {a.png}")
    if a.paint_in:
        check_paint_in(text, a.paint_in, res["s"]["rgba"], w, h, storage, a.png)


def check_paint_in(text, dur, static_rgba, w, h, storage, png):
    """The self-painting shader: background only at t=0, no pixel's coverage decreasing,
    and at t >= dur the same bytes as the static shader (minified too)."""
    from forge.svg import read_svg
    sc = read_svg(text)
    sc.paint_in = dur
    src = sc.compile()
    mini = minify(src)
    st = base64.b64encode(sc.data_buffer).decode() if sc.data_buffer is not None else storage
    times = [0.0] + [dur * f for f in (0.125, 0.25, 0.5, 0.75)] + [dur + 0.01]
    jobs = [{"id": f"p{t}", "kind": "render", "wgsl": src, "width": w, "height": h, "time": t, "storage": st}
            for t in times]
    jobs.append({"id": "pm", "kind": "render", "wgsl": mini, "width": w, "height": h, "time": dur + 0.01, "storage": st})
    bg = read_svg(text)
    bg.shapes = []
    jobs.append({"id": "bg", "kind": "render", "wgsl": bg.compile(), "width": w, "height": h})
    res = run_jobs(jobs)
    bad = [k for k, v in res.items() if not v["ok"]]
    if bad:
        report("paint-in renders", False, res[bad[0]].get("error", ""))
        return
    report("paint-in: t=0 shows only the background", res[f"p{times[0]}"]["rgba"] == res["bg"]["rgba"])
    frames = [over_white(image(res[f"p{t}"], w, h), True) for t in times]
    # coverage (alpha) only grows as shapes are added; ink can fall when light paints over dark
    alpha = [image(res[f"p{t}"], w, h)[..., 3].astype(np.int64) for t in times]
    cov = [float(x.sum()) for x in alpha]
    print("paint-in coverage by time: " + ", ".join(f"t={t:.2f}: {c / max(cov[-1], 1):.0%}" for t, c in zip(times, cov)))
    report("paint-in: no pixel's coverage ever decreases", all(bool((b >= a).all()) for a, b in zip(alpha, alpha[1:])))
    report("paint-in: finished frame identical to the static shader", res[f"p{times[-1]}"]["rgba"] == static_rgba)
    report("paint-in: minified finished frame identical", res["pm"]["rgba"] == static_rgba)
    if png:
        from forge.gpu import save_png
        out = png.replace(".png", "_paint.png")
        save_png(out, np.concatenate(frames, axis=1))
        print(f"paint-in frames at {', '.join(f'{t:.2f}' for t in times)} s: {out}")


def cmd_glsl(a: argparse.Namespace) -> None:
    from forge.glsl import GLSLError, glsl_to_wgsl, webgl_reference_source
    src = Path(a.file).read_text()
    try:
        c = glsl_to_wgsl(src, stage=a.stage, filename=a.file, backend=a.backend)
    except GLSLError as e:
        report("convert", False, str(e))
        return
    for n in c.notes:
        print(f"note: {n}")
    mini = minify(c.wgsl)
    print(f"{c.stage}{' (Shadertoy)' if c.shadertoy else ''} via {c.backend}: glsl {len(src)} B -> "
          f"wgsl {len(c.wgsl)} B -> minified {len(mini)} B")
    report("naga validates WGSL", naga_check(c.wgsl))
    report("naga validates minified", naga_check(mini))
    jobs = [{"id": "c", "kind": "compile", "wgsl": c.wgsl}, {"id": "cm", "kind": "compile", "wgsl": mini}]
    times = [float(t) for t in a.times.split(",")]
    w = a.size
    h = round(w * 9 / 16)
    channels = "iChannel" in src
    if c.shadertoy and not channels:
        ref = webgl_reference_source(src)
        for t in times:
            jobs += [{"id": f"r{t}", "kind": "webgl", "glsl": ref, "width": w, "height": h, "time": t},
                     {"id": f"w{t}", "kind": "render", "wgsl": c.wgsl, "width": w, "height": h, "time": t},
                     {"id": f"m{t}", "kind": "render", "wgsl": mini, "width": w, "height": h, "time": t}]
    res = run_jobs(jobs)
    report("Tint compiles WGSL", res["c"]["ok"], res["c"].get("error", "")[:300])
    report("Tint compiles minified", res["cm"]["ok"], res["cm"].get("error", "")[:300])
    if not c.shadertoy:
        report("pixel comparison", None, "(not Shadertoy code: no reference renderer; compiled only)")
        return
    if channels:
        report("pixel comparison", None, "(uses iChannel textures: compiled only)")
        return
    sides = []
    for t in times:
        r, g, mm = res[f"r{t}"], res[f"w{t}"], res[f"m{t}"]
        if not (r["ok"] and g["ok"] and mm["ok"]):
            report(f"render t={t}", False, "; ".join(x.get("error", "") for x in (r, g, mm) if not x["ok"])[:400])
            continue
        ri = image(r, w, h)[..., :3].astype(float)
        gi = image(g, w, h)[..., :3].astype(float)
        d = np.abs(ri - gi)
        mse = float((d ** 2).mean())
        psnr = 10 * np.log10(255 ** 2 / mse) if mse else 99.0
        print(f"t={t}: vs WebGL mean error {d.mean():.3f}/255, max {d.max():.0f}, "
              f"{(d.max(axis=2) > 8).mean():.2%} of pixels off by more than 8, PSNR {psnr:.1f} dB")
        report(f"t={t} matches WebGL (PSNR at least 30 dB)", psnr >= 30)
        report(f"t={t} minified draws identically", g["rgba"] == mm["rgba"])
        sides.append(np.concatenate([ri, gi, np.clip(d * 8, 0, 255)], axis=1))
    if a.png and sides:
        from forge.gpu import save_png
        save_png(a.png, np.concatenate(sides, axis=0))
        print(f"rows per time: WebGL | WGSL | difference x8: {a.png}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("minify")
    m.add_argument("file")
    m.add_argument("--dispatch", default="4,1,1")
    m.add_argument("--no-aliases", action="store_true")
    m.add_argument("-o", "--out")
    s = sub.add_parser("svg")
    s.add_argument("file")
    s.add_argument("--size", type=int, default=256)
    s.add_argument("--png")
    s.add_argument("--paint-in", type=float, default=None,
                   help="also check the self-painting shader over this many seconds")
    g = sub.add_parser("glsl")
    g.add_argument("file")
    g.add_argument("--size", type=int, default=256)
    g.add_argument("--times", default="0,1.7")
    g.add_argument("--stage", choices=["frag", "vert", "compute"])
    g.add_argument("--backend", default="auto", choices=["auto", "naga", "glslang"])
    g.add_argument("--png")
    a = ap.parse_args()
    {"minify": cmd_minify, "svg": cmd_svg, "glsl": cmd_glsl}[a.cmd](a)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

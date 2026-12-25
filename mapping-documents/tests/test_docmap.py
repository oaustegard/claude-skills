"""Tests on hand-built PDFs; the LLM call is mocked."""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import docmap  # noqa: E402
import pytest  # noqa: E402


def make_pdf(path, pages):
    """pages: list of lists of (font 1=regular 2=bold, size, y, text)."""
    n = len(pages)
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            "<< /Type /Pages /Count %d /Kids [%s] >>" % (n, " ".join(f"{5 + 2 * i} 0 R" for i in range(n))),
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"]
    for i, lines in enumerate(pages):
        s = "".join(f"BT /F{f} {sz} Tf 72 {y} Td ({t}) Tj ET\n" for f, sz, y, t in lines)
        objs.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
                    "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>" % (6 + 2 * i))
        objs.append(f"<< /Length {len(s)} >>\nstream\n{s}endstream")
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode()
    path.write_bytes(out)


def body(y, tag):
    return [(1, 10, y - 14 * i, f"{tag} body text line number {i} with enough words.") for i in range(4)]


def run(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["docmap.py", *map(str, argv)])
    docmap.main()


def test_pdf_without_text_does_not_crash(tmp_path, monkeypatch):
    make_pdf(tmp_path / "blank.pdf", [[]])
    run(monkeypatch, tmp_path / "blank.pdf", "--out", tmp_path / "o", "--structure-only")
    assert (tmp_path / "o" / "blank_MAP.md").exists()


def test_last_section_reports_its_end_page(tmp_path):
    make_pdf(tmp_path / "p.pdf", [[(2, 14, 700, "1 Introduction"), *body(670, "a")],
                                  body(700, "b"), body(700, "c")])
    sections, _ = docmap.parse_structure(str(tmp_path / "p.pdf"))
    assert (sections[-1].page_start, sections[-1].page_end) == (1, 3)


def test_repeated_headings_keep_their_own_semantics(tmp_path, monkeypatch):
    make_pdf(tmp_path / "p.pdf", [[(2, 14, 700, "Results"), *body(670, "alpha"),
                                   (2, 14, 500, "Results"), *body(470, "beta")]])
    sections, _ = docmap.parse_structure(str(tmp_path / "p.pdf"))
    monkeypatch.setattr(docmap, "_semantic_extract", lambda s, *a: {
        "summary": "alpha" if "alpha" in s.text else "beta"})
    sem = docmap.extract_semantics(sections, "paper", "fake")
    assert sorted(v["summary"] for v in sem.values()) == ["alpha", "beta"]


def test_usage_snippet_points_at_the_real_source_pdf(tmp_path, monkeypatch):
    src = tmp_path / "my papers"
    src.mkdir()
    make_pdf(src / "a paper.pdf", [[(2, 14, 700, "1 Introduction"), *body(670, "a")]])
    run(monkeypatch, src / "a paper.pdf", "--out", tmp_path / "docs", "--structure-only")
    usage = (tmp_path / "docs" / "a paper_USAGE.md").read_text()
    assert f"Source document: `{src / 'a paper.pdf'}`" in usage
    assert f"**`{src / 'a paper.pdf'}`** — the original" in usage


def test_outputs_are_written_as_utf8_under_an_ascii_locale(tmp_path):
    make_pdf(tmp_path / "p.pdf", [[(2, 14, 700, "1 Introduction"), *body(670, "a")]])
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    r = subprocess.run([sys.executable, docmap.__file__, str(tmp_path / "p.pdf"),
                        "--out", str(tmp_path), "--structure-only"],
                       env=env, capture_output=True, text=True, errors="replace")
    assert r.returncode == 0, r.stderr


def test_body_only_pdf_maps_its_text(tmp_path, monkeypatch):
    make_pdf(tmp_path / "plain.pdf", [body(700, "first"), body(700, "second")])
    sections, _ = docmap.parse_structure(str(tmp_path / "plain.pdf"))
    assert len(sections) == 1
    assert (sections[0].page_start, sections[0].page_end) == (1, 2)
    assert "first body text" in sections[0].text and "second body text" in sections[0].text
    run(monkeypatch, tmp_path / "plain.pdf", "--out", tmp_path / "o", "--structure-only")
    assert "§document" in (tmp_path / "o" / "plain_MAP.md").read_text()


@pytest.mark.parametrize("data", [b"", b"not a pdf", b"%PDF-1.4\ngarbage"])
def test_unreadable_input_gives_one_line_error(tmp_path, data):
    (tmp_path / "bad.pdf").write_bytes(data)
    script = Path(docmap.__file__)
    r = subprocess.run([sys.executable, str(script), str(tmp_path / "bad.pdf"), "--out",
                        str(tmp_path / "o"), "--structure-only"], capture_output=True, text=True)
    assert r.returncode != 0
    assert "Traceback" not in r.stderr
    assert [l for l in r.stderr.splitlines() if l.startswith("Error:")] == r.stderr.splitlines()[-1:]

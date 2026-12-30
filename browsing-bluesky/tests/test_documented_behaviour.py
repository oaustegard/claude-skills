import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bsky


def test_documented_import_works():
    code = (f"import sys; sys.path.insert(0, {str(ROOT)!r}); "
            "from browsing_bluesky import search_posts, clear_session, analyze_accounts")
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, cwd="/")
    assert r.returncode == 0, r.stderr


def test_images_on_a_quote_post_are_reported():
    media = {"images": [{"alt": "a chart"}]}
    post = {"uri": "at://d/c/r", "record": {"embed": {"media": media}},
            "embed": {"media": {"images": [{"fullsize": "https://cdn.test/1"}]}}}
    out = bsky._parse_post(post)
    assert out["image_alts"] == ["a chart"]
    assert out["images"][0]["url"] == "https://cdn.test/1"


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_firehose_tokenizer_keeps_non_ascii_words():
    js = ("const src=require('fs').readFileSync(process.argv[1],'utf8')"
          ".replace(/^#!.*/,'').replace(/\\nmain\\(\\);\\s*$/,'');"
          "const S=new Function('require',src+';return ZeitgeistSampler')"
          "(n=>n==='path'?require('path'):{});"
          "console.log(new S().tokenize('Café naïve привет').join(','))")
    r = subprocess.run(["node", "-e", js, str(ROOT / "scripts" / "zeitgeist-sample.js")],
                       capture_output=True, text=True)
    assert r.stdout.strip() == "café,naïve,привет", r.stderr

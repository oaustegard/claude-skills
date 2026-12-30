#!/usr/bin/env python3
"""Review papers published on rxiv (papers as AT Protocol records).

Working directory layout (DIR):
    version.json   {"uri", "cid", "value"}: the version record as the PDS served it
    <paths>        every file of the version, as listed in value.source.files
    review.json    the com.minomobi.rxiv.review record being written
    published.json written by `publish`; blocks a second publish

Commands (exit 0 ok, 1 the check failed, 2 usage or network error):
    fetch TARGET --out DIR [--no-blobs]   download a version, verify every hash
    reviews TARGET                        list the reviews a paper already has
    show AT_URI                           read one record straight from its author's PDS
    template DIR --model M --tool T       write a review.json to fill in
    validate DIR [--online]               schema, placeholders, quote grounding
    publish DIR [--yes] [--as muninn|oskar] [--again]
                                          dry run unless --yes; public, permanent

TARGET: an rxiv URL (https://rxiv.mino.mobi/HANDLE/SLUG/vN/), HANDLE/SLUG[/vN],
or an at:// URI of a paper or version. Without vN the paper's latest version.
Standard library only.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
APPVIEW = "https://public.api.bsky.app/xrpc"
PLC = "https://plc.directory"
CONSTELLATION = "https://constellation.microcosm.blue"
READER = "https://rxiv.mino.mobi"
VERSION_NSID = "com.minomobi.rxiv.version"
PAPER_NSID = "com.minomobi.rxiv.paper"
REVIEW_NSID = "com.minomobi.rxiv.review"
UA = "rxiv-review-skill/0.1"


class RxivError(Exception):
    """Network or usage failure: the answer is unknown, not 'no'."""


# ── HTTP ────────────────────────────────────────────────────────────────

def http(url, data=None, headers=None, method=None, timeout=60, raw=False):
    hdrs = {"User-Agent": UA}
    hdrs.update(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    last = None
    for attempt in range(4):
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = r.read()
                if raw:
                    return out
                try:
                    return json.loads(out)
                except ValueError:
                    raise RxivError(f"reply from {url.split('?')[0]} is not JSON: {out[:200]!r}")
        except urllib.error.HTTPError as e:
            detail = e.read()[:500].decode("utf-8", "replace")
            last = f"HTTP {e.code} from {url.split('?')[0]}: {detail}"
            if e.code not in (429, 500, 502, 503, 504):
                raise RxivError(last)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = f"{type(e).__name__} from {url.split('?')[0]}: {e}"
        time.sleep(1.5 * (attempt + 1))
    raise RxivError(last)


def q(**params):
    return urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})


# ── identity and records ────────────────────────────────────────────────

def resolve_actor(actor):
    actor = actor.lstrip("@")
    if actor.startswith("did:"):
        return actor
    return http(f"{APPVIEW}/com.atproto.identity.resolveHandle?{q(handle=actor)}")["did"]


def pds_of(did):
    if did.startswith("did:plc:"):
        doc = http(f"{PLC}/{did}")
    elif did.startswith("did:web:"):
        doc = http(f"https://{did[8:]}/.well-known/did.json")
    else:
        raise RxivError(f"unsupported DID method: {did}")
    for s in doc.get("service", []):
        if s.get("id", "").endswith("#atproto_pds"):
            return s["serviceEndpoint"].rstrip("/")
    raise RxivError(f"{did} lists no #atproto_pds service")


def get_record(pds, did, collection, rkey):
    return http(f"{pds}/xrpc/com.atproto.repo.getRecord?"
                + q(repo=did, collection=collection, rkey=rkey))


def parse_target(t):
    """TARGET -> (actor, slug, n or None). at:// URIs give a DID as the actor."""
    t = t.strip()
    if t.startswith("at://"):
        did, coll, rkey = (t[5:].split("/") + [None, None])[:3]
        if coll == VERSION_NSID:
            m = re.fullmatch(r"(.+)-v(\d+)", rkey or "")
            if not m:
                raise RxivError(f"version rkey is not SLUG-vN: {rkey}")
            return did, m.group(1), int(m.group(2))
        if coll == PAPER_NSID and rkey:
            return did, rkey, None
        raise RxivError(f"not a paper or version URI: {t}")
    if t.startswith(urllib.parse.urlparse(READER).netloc + "/"):
        t = "https://" + t
    path = urllib.parse.urlparse(t).path if "://" in t else t
    parts = [p for p in path.split("/") if p]
    if len(parts) < 2:
        raise RxivError(f"expected HANDLE/SLUG[/vN], got: {t}")
    n = None
    if len(parts) > 2 and re.fullmatch(r"v\d+", parts[2]):
        n = int(parts[2][1:])
    return parts[0], parts[1], n


def locate(target):
    """Resolve TARGET to the version record. Returns dict with did, pds, slug,
    paper_uri, uri, cid, value."""
    actor, slug, n = parse_target(target)
    did = resolve_actor(actor)
    pds = pds_of(did)
    paper_uri = f"at://{did}/{PAPER_NSID}/{slug}"
    if n is None:
        paper = get_record(pds, did, PAPER_NSID, slug)["value"]
        latest = paper.get("latest")
        uri = latest.get("uri") if isinstance(latest, dict) else latest
        if not uri:
            raise RxivError(f"paper {paper_uri} names no latest version")
        rkey = uri.rsplit("/", 1)[1]
    else:
        rkey = f"{slug}-v{n}"
    rec = get_record(pds, did, VERSION_NSID, rkey)
    return {"did": did, "pds": pds, "slug": slug, "paper_uri": paper_uri,
            "uri": rec["uri"], "cid": rec["cid"], "value": rec["value"]}


# ── content addresses ───────────────────────────────────────────────────

def raw_cid(data):
    """CIDv1, raw codec, sha256: the address a PDS gives a blob (bafkrei...)."""
    b = b"\x01\x55\x12\x20" + hashlib.sha256(data).digest()
    return "b" + base64.b32encode(b).decode().lower().rstrip("=")


def safe_path(root, rel):
    if rel.startswith("/") or ".." in rel.split("/"):
        raise RxivError(f"unsafe path in record: {rel}")
    return os.path.join(root, *rel.split("/"))


# ── fetch ───────────────────────────────────────────────────────────────

def cmd_fetch(a):
    v = locate(a.target)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "version.json"), "w") as f:
        json.dump({"uri": v["uri"], "cid": v["cid"], "value": v["value"]}, f, indent=1)
    val = v["value"]
    print(f"{v['uri']}\n  cid    {v['cid']}\n  title  {val.get('title')}")
    print(f"  status {val.get('status')}  {val.get('statusNote', '')}")
    for au in val.get("authors", []):
        print(f"  author {au.get('name')} [{au.get('kind', 'person')}]: {au.get('contribution', '')}")
    if val.get("code"):
        print(f"  code   {json.dumps(val['code'])}")
    bad = 0
    print(f"\n  {'file':36} {'role':12} {'bytes':>8}  check")
    for fl in val["source"]["files"]:
        path = fl["path"]
        dest = safe_path(a.out, path)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if "text" in fl:
            data = fl["text"].encode("utf-8")
            ok = "inline"
            if fl.get("sha256"):
                ok = "sha256 ok" if hashlib.sha256(data).hexdigest() == fl["sha256"] else "SHA256 MISMATCH"
        elif a.no_blobs and fl.get("role") != "document" and path != val["source"]["entry"]:
            print(f"  {path:36} {fl.get('role', ''):12} {'-':>8}  skipped (--no-blobs)")
            continue
        else:
            cid = fl["blob"]["ref"]["$link"]
            data = http(f"{v['pds']}/xrpc/com.atproto.sync.getBlob?" + q(did=v["did"], cid=cid),
                        raw=True, timeout=120)
            ok = "cid ok" if raw_cid(data) == cid else "CID MISMATCH"
        if ok.isupper() or "MISMATCH" in ok:
            bad += 1
        with open(dest, "wb") as f:
            f.write(data)
        print(f"  {path:36} {fl.get('role', ''):12} {len(data):>8}  {ok}")
    if bad:
        print(f"\n{bad} file(s) failed their hash: do not review this copy.", file=sys.stderr)
        return 1
    print(f"\nentry: {val['source']['entry']}  format: {val['source']['format']}  -> {a.out}")
    return 0


# ── reviews of a paper ──────────────────────────────────────────────────

def constellation_links(target, path):
    out, cursor = [], None
    while True:
        r = http(f"{CONSTELLATION}/links?" + q(target=target, collection=REVIEW_NSID,
                                               path=path, limit=100, cursor=cursor))
        out += r.get("linking_records", [])
        cursor = r.get("cursor")
        if not cursor:
            return out


def as_dict(v):
    """v if it is an object, else an empty one."""
    return v if isinstance(v, dict) else {}


def as_list(v):
    """v if it is an array, else an empty one."""
    return v if isinstance(v, list) else []


def cmd_reviews(a):
    v = locate(a.target)
    found = {}
    for target, path in ((v["paper_uri"], ".paper"), (v["uri"], ".subject.uri")):
        for r in constellation_links(target, path):
            found[(r["did"], r["rkey"])] = r
    if not found:
        print(f"no reviews of {v['paper_uri']} in Constellation")
        return 0
    print(f"{len(found)} review(s) of {v['paper_uri']}\n")
    for (did, rkey) in sorted(found):
        try:
            rec = get_record(pds_of(did), did, REVIEW_NSID, rkey)
        except RxivError as e:
            print(f"at://{did}/{REVIEW_NSID}/{rkey}\n  unreadable: {e}\n")
            continue
        # other people's records: the PDS does not check this lexicon, so trust no shape
        r = as_dict(rec["value"])
        rv = as_dict(r.get("reviewer"))
        who = rv.get("name") or "(repository owner)"
        if rv.get("kind") == "agent":
            who += f" [agent: {rv.get('model') or 'model unnamed'}; operator {rv.get('operator') or 'NOT NAMED'}]"
        tally = {}
        for c in as_list(r.get("checks")):
            status = str(as_dict(c).get("status", "no status"))
            tally[status] = tally.get(status, 0) + 1
        print(rec["uri"])
        print(f"  {r.get('kind')} / {r.get('verdict', 'no verdict')} by {who}")
        subject = str(as_dict(r.get("subject")).get("uri", "unnamed version"))
        print(f"  of {subject.rsplit('/', 1)[-1]}  {str(r.get('createdAt', ''))[:10]}")
        answers = as_dict(r.get("respondsTo")).get("uri")
        print(f"  checks {tally or 'none'}; findings {len(as_list(r.get('findings')))}"
              + (f"; answers {answers}" if answers else ""))
        nc = as_list(as_dict(r.get("scope")).get("notCovered"))
        if nc:
            print(f"  not covered: {', '.join(map(str, nc))}")
        print()
    return 0


def cmd_show(a):
    parts = a.uri.split("/")
    if not a.uri.startswith("at://") or len(parts) != 5:
        raise RxivError(f"expected at://DID/COLLECTION/RKEY, got: {a.uri}")
    did, coll, rkey = parts[2:]
    rec = get_record(pds_of(did), did, coll, rkey)
    print(f"{rec['uri']}\n{rec['cid']}")
    print(json.dumps(rec["value"], indent=1, ensure_ascii=False))
    return 0


# ── template ────────────────────────────────────────────────────────────

def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def load_version(d):
    p = os.path.join(d, "version.json")
    if not os.path.exists(p):
        raise RxivError(f"{p} missing: run `fetch` first")
    with open(p) as f:
        return json.load(f)


def cmd_template(a):
    ver = load_version(a.dir)
    out = os.path.join(a.dir, "review.json")
    if os.path.exists(out) and not a.force:
        raise RxivError(f"{out} exists; pass --force to overwrite")
    val = ver["value"]
    operator = resolve_actor(a.operator)
    docs = [f["path"] for f in val["source"]["files"] if f.get("role") == "document"]
    reviewer = {"name": a.name, "kind": "agent", "model": a.model, "tool": a.tool,
                "operator": operator}
    if a.operator_name:
        reviewer["operatorName"] = a.operator_name
    if a.reviewer_did:
        reviewer["did"] = a.reviewer_did
    elif os.environ.get("MUNINN_BSKY_DID") and a.name.lower() == "muninn":
        reviewer["did"] = os.environ["MUNINN_BSKY_DID"]
    rec = {
        "$type": REVIEW_NSID,
        "subject": {"uri": ver["uri"], "cid": ver["cid"]},
        "paper": val["paper"],
        "kind": "review",
        "verdict": "TODO",
        "reviewer": reviewer,
        "scope": {"covered": ["TODO"], "notCovered": ["TODO"], "files": docs or [val["source"]["entry"]],
                  "method": "TODO"},
        "checks": [{"id": "C01", "claim": "TODO", "status": "not-checked", "how": "TODO",
                    "target": {"file": val["source"]["entry"], "exact": "TODO"}}],
        "findings": [{"id": "F01", "severity": "minor", "text": "TODO",
                      "target": {"file": val["source"]["entry"], "exact": "TODO"}}],
        "body": "TODO",
        "createdAt": now(),
    }
    with open(out, "w") as f:
        json.dump(rec, f, indent=1, ensure_ascii=False)
    print(f"wrote {out}: replace every TODO (validate fails while one remains)")
    return 0


# ── validation ──────────────────────────────────────────────────────────

def graphemes(s):
    """Approximate grapheme count: codepoints minus combining marks, joiners,
    variation selectors and the codepoint after a joiner. Never above the
    codepoint count, within a few of the real count for ordinary text."""
    n, after_zwj = 0, False
    for ch in s:
        if ch == "\u200d":
            after_zwj = True
            continue
        if unicodedata.category(ch).startswith("M") or "\ufe00" <= ch <= "\ufe0f":
            continue
        if after_zwj:
            after_zwj = False
            continue
        n += 1
    return n


def load_lexicons():
    docs = {}
    for name in ("review", "defs"):
        with open(os.path.join(ASSETS, f"com.minomobi.rxiv.{name}.json")) as f:
            d = json.load(f)
        docs[d["id"]] = d["defs"]
    return docs


STRONGREF = {"type": "object", "required": ["uri", "cid"],
             "properties": {"uri": {"type": "string", "format": "at-uri"},
                            "cid": {"type": "string", "maxLength": 128}}}


def resolve_ref(ref, nsid, lex):
    if ref == "com.atproto.repo.strongRef":
        return STRONGREF, nsid
    if ref.startswith("#"):
        return lex[nsid][ref[1:]], nsid
    ns, _, name = ref.partition("#")
    return lex[ns][name or "main"], ns


def walk(val, sch, path, nsid, lex, errs, warns):
    t = sch.get("type")
    if t == "ref":
        s2, ns2 = resolve_ref(sch["ref"], nsid, lex)
        s2 = s2.get("record", s2)
        return walk(val, s2, path, ns2, lex, errs, warns)
    if t == "object":
        if not isinstance(val, dict):
            return errs.append(f"{path}: expected an object")
        for r in sch.get("required", []):
            if r not in val:
                errs.append(f"{path}.{r}: required field missing")
        props = sch.get("properties", {})
        for k, v in val.items():
            if k == "$type" and path == "$":
                continue
            if k not in props:
                warns.append(f"{path}.{k}: not in the lexicon (the reader will ignore it)")
                continue
            walk(v, props[k], f"{path}.{k}", nsid, lex, errs, warns)
    elif t == "array":
        if not isinstance(val, list):
            return errs.append(f"{path}: expected an array")
        if "maxLength" in sch and len(val) > sch["maxLength"]:
            errs.append(f"{path}: {len(val)} items, limit {sch['maxLength']}")
        for i, it in enumerate(val):
            walk(it, sch["items"], f"{path}[{i}]", nsid, lex, errs, warns)
    elif t == "string":
        if not isinstance(val, str):
            return errs.append(f"{path}: expected a string")
        if "maxLength" in sch and len(val.encode("utf-8")) > sch["maxLength"]:
            errs.append(f"{path}: {len(val.encode('utf-8'))} bytes, limit {sch['maxLength']}")
        if "maxGraphemes" in sch and graphemes(val) > sch["maxGraphemes"]:
            errs.append(f"{path}: about {graphemes(val)} characters, limit {sch['maxGraphemes']}")
        fmt = sch.get("format")
        if fmt == "at-uri" and not val.startswith("at://"):
            errs.append(f"{path}: not an at-uri")
        if fmt == "did" and not val.startswith("did:"):
            errs.append(f"{path}: not a DID")
        if fmt == "datetime" and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)", val):
            errs.append(f"{path}: not an RFC 3339 datetime")
        kv = sch.get("knownValues")
        if kv and val not in kv:
            warns.append(f"{path}: '{val}' is not one of {kv}")
    elif t == "integer" and not isinstance(val, int):
        errs.append(f"{path}: expected an integer")
    elif t == "boolean" and not isinstance(val, bool):
        errs.append(f"{path}: expected a boolean")


def find_todos(val, path, out):
    if isinstance(val, str):
        if re.search(r"\bTODO\b", val):
            out.append(path)
    elif isinstance(val, dict):
        for k, v in val.items():
            find_todos(v, f"{path}.{k}", out)
    elif isinstance(val, list):
        for i, v in enumerate(val):
            find_todos(v, f"{path}[{i}]", out)


def ws(s):
    return re.sub(r"\s+", " ", s).strip()


def strip_md(s):
    s = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", s)
    s = re.sub(r"^\s{0,3}#{1,6}\s+", "", s, flags=re.M)
    s = re.sub(r"(\*\*|__|\*|`|_)", "", s)
    return ws(s)


def place(text, tgt):
    """How many times the quoted target occurs in the source text.
    Marks are dropped from both sides, as the spec reads the quote."""
    ex = tgt.get("exact", "")
    best = 0
    for f in (ws, strip_md):
        hay, e = f(text), f(ex)
        if not e:
            continue
        pre, suf = f(tgt.get("prefix", "")), f(tgt.get("suffix", ""))
        pat = (re.escape(pre) + r"\s?" if pre else "") + re.escape(e) + (r"\s?" + re.escape(suf) if suf else "")
        best = max(best, len(re.findall(pat, hay)))
    return best


def check_quotes(rec, d, ver, errs, warns):
    entry = ver["value"]["source"]["entry"]
    files = {f["path"]: f for f in ver["value"]["source"]["files"]}
    cache, claimed = {}, {}
    items = [(f"checks[{i}]", c) for i, c in enumerate(rec.get("checks", []))] + \
            [(f"findings[{i}]", c) for i, c in enumerate(rec.get("findings", []))]
    for where, it in items:
        tgt = it.get("target")
        if not tgt:
            continue
        if not tgt.get("exact"):
            if not tgt.get("section"):
                warns.append(f"{where}.target: no exact quote and no section; the note will not be placed")
            continue
        fp = tgt.get("file", entry)
        if fp not in files:
            errs.append(f"{where}.target.file: '{fp}' is not a file of this version")
            continue
        if fp not in cache:
            # published papers store even their documents as blobs: read the fetched file
            try:
                with open(safe_path(d, fp), encoding="utf-8") as f:
                    cache[fp] = f.read()
            except (OSError, UnicodeDecodeError):
                cache[fp] = files[fp].get("text")
        if cache[fp] is None:
            errs.append(f"{where}.target.file: '{fp}' is a blob that is not fetched or not UTF-8 text")
            continue
        key = (fp, ws(tgt["exact"]), ws(tgt.get("prefix", "")), ws(tgt.get("suffix", "")))
        if key in claimed:
            warns.append(f"{where}.target: same quote as {claimed[key]}; the reader marks one note per "
                         f"span and shows this one as 'not placed'. Quote a different span")
        else:
            claimed[key] = where
        n = place(cache[fp], tgt)
        if n == 0:
            errs.append(f"{where}.target.exact: not found in {fp} (would show as 'not placed'): "
                        f"{tgt['exact'][:70]!r}")
        elif n > 1 and not (tgt.get("prefix") or tgt.get("suffix")):
            warns.append(f"{where}.target.exact: occurs {n} times in {fp}; add prefix/suffix: "
                         f"{tgt['exact'][:50]!r}")


def validate(d, online=False):
    """Returns (errors, warnings, summary). Never raises on a bad review."""
    errs, warns = [], []
    ver = load_version(d)
    rp = os.path.join(d, "review.json")
    if not os.path.exists(rp):
        raise RxivError(f"{rp} missing: run `template` first")
    try:
        with open(rp, encoding="utf-8") as f:
            rec = json.load(f)
    except ValueError as e:
        raise RxivError(f"{rp} is not valid JSON: {e}")
    lex = load_lexicons()
    walk(rec, {"type": "ref", "ref": "#main"}, "$", REVIEW_NSID, lex, errs, warns)
    todos = []
    find_todos(rec, "$", todos)
    errs += [f"{p}: placeholder TODO left in" for p in todos]
    if any(": expected " in e for e in errs):  # the checks below assume these shapes
        return errs, warns, "shape errors: fix them, then validate again"
    if rec.get("subject", {}).get("uri") != ver["uri"] or rec.get("subject", {}).get("cid") != ver["cid"]:
        errs.append("subject: does not match version.json (uri and cid of the version you fetched)")
    if rec.get("paper") != ver["value"].get("paper"):
        errs.append("paper: does not match the version's own `paper` field")
    rv = rec.get("reviewer") or {}
    if rv.get("kind") == "agent":
        for k in ("model", "tool", "operator"):
            if not rv.get(k):
                errs.append(f"reviewer.{k}: required for an agent (the reader flags a review that names no one)")
    elif not rec.get("reviewer"):
        warns.append("reviewer absent: reads as the repository owner, a person, writing it themselves")
    verdict, kind = rec.get("verdict"), rec.get("kind")
    repro = verdict in ("reproduced", "reproduced-in-part", "not-reproduced")
    if repro and kind not in ("reproduction", "audit"):
        warns.append(f"verdict '{verdict}' on kind '{kind}': reproduction verdicts belong to kind reproduction")
    if kind == "response" and not rec.get("respondsTo"):
        errs.append("respondsTo: required for kind response")
    sc = rec.get("scope") or {}
    if not sc.get("notCovered"):
        warns.append("scope.notCovered empty: say what you did not look at")
    if sc.get("covered") and "rerun" in sc["covered"] and not rec.get("code"):
        warns.append("scope.covered has rerun but `code` (repo, commit) is absent")
    ids = [c.get("id") for c in rec.get("checks", []) if c.get("id")]
    fids = [x.get("id") for x in rec.get("findings", [])]
    for lst, name in ((ids, "checks"), (fids, "findings")):
        if len(set(lst)) != len(lst):
            errs.append(f"{name}: duplicate ids")
    for i, c in enumerate(rec.get("checks", [])):
        if c.get("finding") and c["finding"] not in fids:
            errs.append(f"checks[{i}].finding: '{c['finding']}' names no finding")
        if c.get("status") in ("holds", "fails") and not c.get("how"):
            warns.append(f"checks[{i}] ({c.get('id')}): {c['status']} with no `how`")
    check_quotes(rec, d, ver, errs, warns)
    if online:
        live = get_record(pds_of(ver["uri"].split("/")[2]), ver["uri"].split("/")[2],
                          VERSION_NSID, ver["uri"].rsplit("/", 1)[1])
        if live["cid"] != ver["cid"]:
            errs.append(f"subject.cid: the PDS now serves {live['cid']} for this version")
    tally = {}
    for c in rec.get("checks", []):
        tally[c.get("status")] = tally.get(c.get("status"), 0) + 1
    summary = f"{len(rec.get('checks', []))} checks {tally}; {len(rec.get('findings', []))} findings; " \
              f"verdict {verdict}; body {graphemes(rec.get('body', ''))} chars"
    return errs, warns, summary


def cmd_validate(a):
    errs, warns, summary = validate(a.dir, a.online)
    for w in warns:
        print(f"warn  {w}")
    for e in errs:
        print(f"ERROR {e}")
    print(f"\n{summary}")
    print(f"{len(errs)} error(s), {len(warns)} warning(s)" + ("" if errs else ": ready to show Oskar"))
    return 1 if errs else 0


# ── publish ─────────────────────────────────────────────────────────────

def cmd_publish(a):
    errs, warns, summary = validate(a.dir)
    if not errs:
        errs, warns, summary = validate(a.dir, online=True)
    if errs:
        print("\n".join(f"ERROR {e}" for e in errs), file=sys.stderr)
        print("not publishing: validate fails", file=sys.stderr)
        return 1
    pub = os.path.join(a.dir, "published.json")
    if os.path.exists(pub) and not a.again:
        raise RxivError(f"{pub} exists: this review is already public (--again writes a second record)")
    prefix = "" if a.as_ == "oskar" else "MUNINN_"
    handle = os.environ.get(f"{prefix}BSKY_HANDLE", "").strip()
    pw = os.environ.get(f"{prefix}BSKY_APP_PASSWORD", "").strip()
    if not handle or not pw:
        raise RxivError(f"no {a.as_} Bluesky credentials in the environment")
    did = resolve_actor(handle)
    with open(os.path.join(a.dir, "review.json")) as f:
        rec = json.load(f)
    rv = rec.get("reviewer") or {}
    if rv.get("did") and rv["did"] != did:
        raise RxivError(f"reviewer.did {rv['did']} is not the repository being written to ({did})")
    rec["$type"] = REVIEW_NSID
    rec["createdAt"] = now()
    size = len(json.dumps(rec).encode())
    print(f"{summary}\nrepository {handle} ({did}), record {size} bytes, subject {rec['subject']['uri']}")
    if not a.yes:
        print("\ndry run: nothing written. A review is public and replicated; deleting it later "
              "does not unpublish it. Re-run with --yes after Oskar's go-ahead.")
        return 0
    pds = pds_of(did)
    s = http(f"{pds}/xrpc/com.atproto.server.createSession",
             data={"identifier": handle, "password": pw})
    r = http(f"{pds}/xrpc/com.atproto.repo.createRecord",
             data={"repo": did, "collection": REVIEW_NSID, "record": rec},
             headers={"Authorization": f"Bearer {s['accessJwt']}"})
    with open(pub, "w") as f:
        json.dump({"uri": r["uri"], "cid": r["cid"], "publishedAt": rec["createdAt"]}, f, indent=1)
    print(f"\npublished {r['uri']}\n  cid {r['cid']}\n  reviewer page {READER}/{handle}")
    return 0


# ── CLI ─────────────────────────────────────────────────────────────────

def main(argv=None):
    p = argparse.ArgumentParser(prog="rxiv.py", description=__doc__.split("\n\n")[0])
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("fetch")
    s.add_argument("target")
    s.add_argument("--out", required=True)
    s.add_argument("--no-blobs", action="store_true", help="skip blob files (figures, PDFs, zips)")
    s.set_defaults(fn=cmd_fetch)
    s = sp.add_parser("reviews")
    s.add_argument("target")
    s.set_defaults(fn=cmd_reviews)
    s = sp.add_parser("show")
    s.add_argument("uri")
    s.set_defaults(fn=cmd_show)
    s = sp.add_parser("template")
    s.add_argument("dir")
    s.add_argument("--model", required=True, help="the model as its provider names it")
    s.add_argument("--tool", required=True, help="harness and what it could run")
    s.add_argument("--name", default="Muninn")
    s.add_argument("--operator", default="austegard.com", help="handle or DID of the responsible person")
    s.add_argument("--operator-name", default="Oskar Austegard")
    s.add_argument("--reviewer-did")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_template)
    s = sp.add_parser("validate")
    s.add_argument("dir")
    s.add_argument("--online", action="store_true", help="also confirm the version's CID on its PDS")
    s.set_defaults(fn=cmd_validate)
    s = sp.add_parser("publish")
    s.add_argument("dir")
    s.add_argument("--yes", action="store_true")
    s.add_argument("--as", dest="as_", choices=["muninn", "oskar"], default="muninn")
    s.add_argument("--again", action="store_true")
    s.set_defaults(fn=cmd_publish)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except RxivError as e:
        print(f"rxiv.py: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

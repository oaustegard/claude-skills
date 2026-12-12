#!/usr/bin/env node
/**
 * Pin for `build_lexkb.js --append`: appending to a bundle must give the same
 * index a fresh build would give over the same chunk sequence, and both
 * searchers must read the result identically.
 *
 *   node test_append.js        (from the skill directory; needs node + python3)
 *
 * Exit 0 when every check passes, 1 otherwise.
 */
"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");

const SCRIPTS = path.join(__dirname, "scripts");
const BUILDER = path.join(SCRIPTS, "build_lexkb.js");
const { collectChunks, buildIndex } = require(BUILDER);

const A = {
  "factions.txt": "Liberty is to faction what air is to fire. The latent causes of faction " +
    "are sown in the nature of man.\n\nControlling factions and their majority or minority " +
    "interests is the work of government.\n",
  "powers.txt": "The accumulation of all powers, legislative, executive, and judiciary, in the " +
    "same hands is the very definition of tyranny.\n\nSeparation of powers with checks and " +
    "balances guards liberty.\n",
  "notes/2024.md": "# Notes\n\nThe constructor of a republic must weigh 2024 against 1787.\n",
};
const B = {
  "rivers.txt": "Navigable rivers carry commerce inland; the Mississippi and the Hudson tied " +
    "the frontier to the ports.\n\nCanals extended the rivers where geography allowed.\n",
  "notes/proto.md": "# Proto\n\nJavaScript objects inherit through the __proto__ chain, and " +
    "1787 is a year, not a key.\n",
};
const TARGET = 120; // non-default, so the test sees the bundle's stored params reused

let failed = 0;
function check(name, ok, detail = "") {
  console.log(`${ok ? "OK  " : "FAIL"} ${name}${!ok && detail ? `\n     ${detail}` : ""}`);
  if (!ok) failed++;
}

function writeCorpus(dir, files) {
  for (const [rel, text] of Object.entries(files)) {
    fs.mkdirSync(path.dirname(path.join(dir, rel)), { recursive: true });
    fs.writeFileSync(path.join(dir, rel), text);
  }
}

function node(args) {
  return spawnSync("node", [BUILDER, ...args], { encoding: "utf8" });
}

function hits(runtime, bundle, args) {
  const cmd = runtime === "js" ? ["node", path.join(bundle, "search.js")] : ["python3", path.join(bundle, "search.py")];
  const r = spawnSync(cmd[0], [cmd[1], "--index", bundle, ...args, "--k", "5"], { encoding: "utf8" });
  if (r.status !== 0) return { error: r.stderr.trim().split("\n").slice(-1)[0] };
  return JSON.parse(r.stdout).hits.map((h) => [h.id, h.score, h.text]);
}

function sortedPostings(idx) {
  return JSON.stringify(Object.entries(idx.postings).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)));
}

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "lexkb-append-"));
try {
  const ca = path.join(tmp, "a"), cb = path.join(tmp, "b");
  writeCorpus(ca, A);
  writeCorpus(cb, B);
  const exts = new Set(["txt", "md"]);
  const kb = path.join(tmp, "kb");

  let r = node([ca, "--ext", "txt,md", "--out", kb, "--target-chars", String(TARGET), "--min-chars", "10"]);
  check("build base bundle", r.status === 0, r.stderr);

  // 1. append == fresh build over the concatenated chunk sequence, byte for byte
  r = node([cb, "--append", kb]);
  check("append exits 0", r.status === 0, r.stderr);
  const chunksA = collectChunks(ca, exts, TARGET, 10);
  const chunksB = collectChunks(cb, exts, TARGET, 10);
  const expected = buildIndex(chunksA.concat(chunksB), 1.5, 0.75,
    { target_chars: TARGET, min_chars: 10, ext: "txt,md" });
  const gotIndex = fs.readFileSync(path.join(kb, "index.json"), "utf8");
  check("index.json identical to a fresh build", gotIndex === JSON.stringify(expected));
  const gotChunks = fs.readFileSync(path.join(kb, "chunks.jsonl"), "utf8");
  const wantChunks = chunksA.concat(chunksB).map((c) => JSON.stringify(c)).join("\n") + "\n";
  check("chunks.jsonl identical to a fresh build", gotChunks === wantChunks);
  const n = chunksA.length + chunksB.length;
  check("SKILL.md chunk count updated",
    fs.readFileSync(path.join(kb, "SKILL.md"), "utf8").includes(`(${n} chunks).`));

  // 2. both searchers read the appended bundle, and agree
  for (const q of [["--core", "rivers", "--expand", "canals"], ["--query", "liberty and faction"],
    ["--core", "__proto__"], ["--query", "constructor 1787"], ["--query", "liberty rivers", "--rm3"]]) {
    const js = hits("js", kb, q), py = hits("py", kb, q);
    check(`parity ${q.join(" ")}`, JSON.stringify(js) === JSON.stringify(py),
      `js=${JSON.stringify(js).slice(0, 200)} py=${JSON.stringify(py).slice(0, 200)}`);
  }
  const top = hits("js", kb, ["--core", "rivers"]);
  check("new doc is retrievable", Array.isArray(top) && top.length > 0 && top[0][0].startsWith("rivers.txt"));
  const proto = hits("js", kb, ["--core", "__proto__"]);
  check("__proto__ term indexed and found", Array.isArray(proto) && proto.length > 0);

  // 3. a clash without --replace fails and leaves the bundle untouched
  const before = fs.readFileSync(path.join(kb, "index.json"));
  r = node([cb, "--append", kb]);
  check("clash without --replace exits 1", r.status === 1 && /already in the bundle/.test(r.stderr), r.stderr);
  check("bundle unchanged after refused append", before.equals(fs.readFileSync(path.join(kb, "index.json"))));

  // 4. --replace supersedes a file: same content as a fresh build of kept ++ new
  const cr = path.join(tmp, "r");
  const revised = { "powers.txt": "Powers revised: the legislature, the executive and the courts " +
    "check one another.\n\nAmbition must be made to counteract ambition.\n\nA third paragraph " +
    "on the judiciary and its independence from the other branches.\n" };
  writeCorpus(cr, revised);
  const kb2 = path.join(tmp, "kb2");
  r = node([cr, "--append", kb, "--replace", "--out", kb2]);
  check("--replace into --out exits 0", r.status === 0, r.stderr);
  check("--out leaves the source bundle untouched", before.equals(fs.readFileSync(path.join(kb, "index.json"))));
  const kept = chunksA.concat(chunksB).filter((c) => c.meta.source_path !== "powers.txt");
  const chunksR = collectChunks(cr, exts, TARGET, 10);
  const want2 = buildIndex(kept.concat(chunksR), 1.5, 0.75, { target_chars: TARGET, min_chars: 10, ext: "txt,md" });
  const got2 = JSON.parse(fs.readFileSync(path.join(kb2, "index.json"), "utf8"));
  check("replace: N, avgdl, doclen match a fresh build",
    got2.N === want2.N && got2.avgdl === want2.avgdl && JSON.stringify(got2.doclen) === JSON.stringify(want2.doclen));
  check("replace: postings match a fresh build", sortedPostings(got2) === sortedPostings(want2));
  const old = hits("js", kb2, ["--core", "accumulation"]);
  check("replace: old text no longer retrievable", Array.isArray(old) && old.length === 0, JSON.stringify(old));
  const q = ["--query", "ambition counteract judiciary"];
  check("replace: parity", JSON.stringify(hits("js", kb2, q)) === JSON.stringify(hits("py", kb2, q)));

  // 5. a packed .skill is refused with the unzip hint
  r = node([cb, "--append", path.join(tmp, "kb.skill")]);
  check(".skill input refused with unzip hint", r.status === 1 && /unzip/.test(r.stderr), r.stderr);

  // 6. an absent prototype-named query term does not crash the JS searcher
  const kb3 = path.join(tmp, "kb3");
  node([cb, "--ext", "txt", "--out", kb3, "--min-chars", "10"]);
  const c = hits("js", kb3, ["--query", "rivers constructor"]);
  check("absent 'constructor' query term does not crash", Array.isArray(c) && c.length > 0, JSON.stringify(c));
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}

console.log(`\nAPPEND: ${failed ? `FAIL (${failed})` : "PASS"}`);
process.exit(failed ? 1 : 0);

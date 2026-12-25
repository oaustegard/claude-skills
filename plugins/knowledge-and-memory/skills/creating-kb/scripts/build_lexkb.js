#!/usr/bin/env node
/**
 * Build a portable, embedding-free lexical KB `.skill` bundle — pure Node, no deps.
 *
 * Pipeline: collect files -> structural chunk -> BM25 inverted index -> write a
 * bundle dir (chunks.jsonl + index.json + SKILL.md + search.js) -> optionally zip
 * to `<name>.skill` (an ordinary zip with a renamed extension).
 *
 * The shipped search.js owns the tokenizer; this builder imports it so the index
 * and queries tokenize identically. The same logic runs in the browser SPA.
 *
 * Usage:
 *   node build_lexkb.js CORPUS_DIR --out out/kb --name mykb \
 *     [--target-chars 0] [--zip] [--ext txt,md,html]
 *   node build_lexkb.js NEW_FILES_DIR --append out/kb [--replace] [--zip]
 * (--append adds files to an unpacked bundle in place, or to --out; it reuses
 *  the bundle's chunking params and tokenizer. --replace supersedes files whose
 *  relative path is already in the bundle; without it a clash is an error.)
 * (--target-chars 0 = whole-document chunks, the default; the searcher returns a
 *  query-focused passage per hit, so big chunks don't flood reasoning context.)
 */
"use strict";

const fs = require("fs");
const path = require("path");
const { tokenize } = require("./search.js");
const { zipStore } = require("./zipstore.js");

const TEMPLATE_DIR = __dirname;
const BUNDLE_SKILL = "bundle_SKILL.md";

// --------------------------------------------------------------------------- //
// Text extraction + structural chunking
// --------------------------------------------------------------------------- //

// Named entities for U+00A0..U+00FF, in code point order, then common others.
const ENTITIES = {
  amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", ndash: "–", mdash: "—",
  lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", hellip: "…", euro: "€", trade: "™",
};
("nbsp iexcl cent pound curren yen brvbar sect uml copy ordf laquo not shy reg macr deg plusmn " +
  "sup2 sup3 acute micro para middot cedil sup1 ordm raquo frac14 frac12 frac34 iquest Agrave " +
  "Aacute Acirc Atilde Auml Aring AElig Ccedil Egrave Eacute Ecirc Euml Igrave Iacute Icirc Iuml " +
  "ETH Ntilde Ograve Oacute Ocirc Otilde Ouml times Oslash Ugrave Uacute Ucirc Uuml Yacute THORN " +
  "szlig agrave aacute acirc atilde auml aring aelig ccedil egrave eacute ecirc euml igrave iacute " +
  "icirc iuml eth ntilde ograve oacute ocirc otilde ouml divide oslash ugrave uacute ucirc uuml " +
  "yacute thorn yuml").split(" ").forEach((n, i) => { ENTITIES[n] = String.fromCharCode(160 + i); });

// One pass, so "&amp;lt;" stays the literal "&lt;". Unknown entities become a space.
function decodeEntities(s) {
  return s.replace(/&(#[xX][0-9a-fA-F]+|#[0-9]+|[a-zA-Z][a-zA-Z0-9]*);/g, (_, e) => {
    if (e[0] === "#") {
      const code = /^#[xX]/.test(e) ? parseInt(e.slice(2), 16) : Number(e.slice(1));
      return code <= 0x10ffff ? String.fromCodePoint(code) : " ";
    }
    return Object.prototype.hasOwnProperty.call(ENTITIES, e) ? ENTITIES[e] : " ";
  });
}

function extractText(file) {
  const raw = fs.readFileSync(file, "utf8");
  const ext = path.extname(file).toLowerCase();
  let title, body;
  if (ext === ".html" || ext === ".htm") {
    const m = raw.match(/<title>([\s\S]*?)<\/title>/i);
    title = m ? decodeEntities(m[1]).trim() : path.basename(file, ext);
    body = decodeEntities(raw.replace(/<(script|style)[^>]*>[\s\S]*?<\/\1>/gi, " ")
      .replace(/<[^>]+>/g, "\n"));
  } else {
    title = path.basename(file, ext);
    body = raw;
    for (const line of raw.split("\n")) {
      if (line.trim()) {
        const t = line.trim().replace(/^#+\s*/, "").trim();
        title = t.length > 80 ? t.slice(0, 80) + "…" : t;
        break;
      }
    }
  }
  const lines = body.split("\n").map((ln) => ln.replace(/[ \t]+/g, " ").replace(/\s+$/, ""));
  return { title, text: lines.join("\n") };
}

function chunkText(text, targetChars) {
  text = text.trim();
  if (!text) return [];
  if (targetChars <= 0) return [text];
  const paras = text.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
  const chunks = [];
  let buf = "";
  for (const p of paras) {
    if (!buf) buf = p;
    else if (buf.length + 2 + p.length <= targetChars) buf += "\n\n" + p;
    else { chunks.push(buf); buf = p; }
  }
  if (buf) chunks.push(buf);
  return chunks;
}

function walk(dir, exts) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full, exts));
    else if (exts.has(path.extname(entry.name).toLowerCase().replace(/^\./, ""))) out.push(full);
  }
  return out;
}

function collectChunks(corpus, exts, targetChars, minChars) {
  const files = walk(corpus, exts).sort();
  const chunks = [];
  for (const file of files) {
    const rel = path.relative(corpus, file).split(path.sep).join("/");
    const { title, text } = extractText(file);
    const pieces = chunkText(text, targetChars);
    pieces.forEach((piece, j) => {
      if (piece.length < minChars) return;
      chunks.push({
        id: `${rel}#chunk-${j}`,
        text: piece,
        meta: { title, source_path: rel, section: rel.includes("/") ? rel.split("/")[0] : "" },
      });
    });
  }
  return chunks;
}

// --------------------------------------------------------------------------- //
// BM25 inverted index
// --------------------------------------------------------------------------- //

// Add chunks as docs doclen.length .. doclen.length+n-1. Shared by build and
// append so both produce byte-identical postings for the same chunk sequence.
function indexChunks(postings, doclen, chunks, tokenizeFn) {
  for (const ch of chunks) {
    const i = doclen.length;
    const toks = tokenizeFn(ch.text);
    doclen.push(toks.length);
    const tf = new Map();
    for (const t of toks) tf.set(t, (tf.get(t) || 0) + 1);
    for (const [term, c] of tf) {
      if (!postings.has(term)) postings.set(term, []);
      postings.get(term).push([i, c]);
    }
  }
}

function finishIndex(postings, doclen, params, build) {
  const N = doclen.length;
  const avgdl = N ? doclen.reduce((s, x) => s + x, 0) / N : 0;
  // df is derivable from postings[t].length, so it is not emitted; idf()
  // computes it on demand. Drops a vocab-sized map from every .skill index.
  // Object.fromEntries defines own properties, so a "__proto__" term survives
  // (plain assignment would set the prototype and drop the term).
  const index = { params };
  if (build) index.build = build;
  Object.assign(index, { N, avgdl, doclen, postings: Object.fromEntries(postings) });
  return index;
}

// build: optional chunking params recorded in the index so a later --append
// chunks new files the same way ({target_chars, min_chars, ext}).
function buildIndex(chunks, k1, b, build = null, tokenizeFn = tokenize) {
  const postings = new Map(); // term -> [[docIdx, tf], ...]
  const doclen = [];
  indexChunks(postings, doclen, chunks, tokenizeFn);
  return finishIndex(postings, doclen, { k1, b }, build);
}

// --------------------------------------------------------------------------- //
// Incremental append
// --------------------------------------------------------------------------- //
// BM25 keeps no per-document weights: the index holds raw tf postings, doc
// lengths and N, and idf/avgdl are derived at query time. Appending therefore
// tokenizes only the new chunks; existing postings are extended, never
// recomputed. Replacing a file drops its docs and renumbers the rest, which
// walks the postings once but still re-tokenizes nothing.

function sourceOf(ch) {
  if (ch.meta && ch.meta.source_path) return ch.meta.source_path;
  const i = ch.id.lastIndexOf("#chunk-");
  return i === -1 ? ch.id : ch.id.slice(0, i);
}

function appendIndex(index, chunks, newChunks, { replace = false, tokenizeFn = tokenize } = {}) {
  if (chunks.length !== index.N || index.doclen.length !== index.N) {
    throw new Error(`bundle is inconsistent: ${chunks.length} chunks, N=${index.N}, ` +
      `${index.doclen.length} doc lengths`);
  }
  const incoming = new Set(newChunks.map(sourceOf));
  const drop = new Set();
  chunks.forEach((ch, i) => { if (incoming.has(sourceOf(ch))) drop.add(i); });
  const clashing = [...new Set([...drop].map((i) => sourceOf(chunks[i])))];
  if (clashing.length && !replace) {
    const shown = clashing.slice(0, 5).join(", ") + (clashing.length > 5 ? ", ..." : "");
    throw new Error(`${clashing.length} file(s) already in the bundle: ${shown}. ` +
      "Pass --replace to supersede them, or rename the new files.");
  }

  const postings = new Map();
  let doclen, kept;
  if (drop.size) {
    const remap = new Array(chunks.length);
    let j = 0;
    for (let i = 0; i < chunks.length; i++) remap[i] = drop.has(i) ? -1 : j++;
    kept = chunks.filter((_, i) => !drop.has(i));
    doclen = index.doclen.filter((_, i) => !drop.has(i));
    for (const [t, pl] of Object.entries(index.postings)) {
      const out = [];
      for (const [d, c] of pl) if (remap[d] >= 0) out.push([remap[d], c]);
      if (out.length) postings.set(t, out);
    }
  } else {
    kept = chunks.slice();
    doclen = index.doclen.slice();
    for (const [t, pl] of Object.entries(index.postings)) postings.set(t, pl.slice());
  }

  indexChunks(postings, doclen, newChunks, tokenizeFn);
  const merged = kept.concat(newChunks);
  const ids = new Set();
  for (const ch of merged) {
    if (ids.has(ch.id)) throw new Error(`duplicate chunk id after append: ${ch.id}`);
    ids.add(ch.id);
  }
  return {
    index: finishIndex(postings, doclen, index.params, index.build || null),
    chunks: merged,
    added: newChunks.length,
    removed: drop.size,
    replacedFiles: clashing,
  };
}

function readBundle(dir) {
  const index = JSON.parse(fs.readFileSync(path.join(dir, "index.json"), "utf8"));
  const raw = fs.readFileSync(path.join(dir, "chunks.jsonl"), "utf8");
  const chunks = raw.split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
  return { index, chunks };
}

// Index new chunks with the bundle's own tokenizer, so they match the existing
// postings and the searcher that ships with the bundle, even if this builder's
// search.js has changed since the bundle was made.
function bundleTokenizer(dir) {
  const p = path.resolve(dir, "search.js");
  if (fs.existsSync(p)) {
    const mod = require(p);
    if (typeof mod.tokenize === "function") return mod.tokenize;
  }
  console.error(`warning: no tokenizer in ${p}; using this builder's tokenizer`);
  return tokenize;
}

// --------------------------------------------------------------------------- //
// Bundle writer
// --------------------------------------------------------------------------- //

function bundleFiles(chunks, index, sourceDesc, name = "lexical-kb") {
  const chunksJsonl = chunks.map((ch) => JSON.stringify(ch)).join("\n") + "\n";
  const indexJson = JSON.stringify(index);
  // Ship both searchers (thin readers of the same neutral JSON index). The
  // consuming agent runs whichever runtime it has — node or python3.
  const searchJs = fs.readFileSync(path.join(TEMPLATE_DIR, "search.js"), "utf8");
  const searchPy = fs.readFileSync(path.join(TEMPLATE_DIR, "search.py"), "utf8");
  let skillMd = fs.readFileSync(path.join(TEMPLATE_DIR, BUNDLE_SKILL), "utf8");
  skillMd = skillMd.split("lexical-kb").join(name);
  skillMd = skillMd.split("{{SOURCE}}").join(sourceDesc).split("{{CHUNK_COUNT}}").join(String(chunks.length));
  return {
    "chunks.jsonl": chunksJsonl,
    "index.json": indexJson,
    "search.js": searchJs,
    "search.py": searchPy,
    "SKILL.md": skillMd,
  };
}

function writeBundle(outDir, files) {
  fs.mkdirSync(outDir, { recursive: true });
  for (const [name, content] of Object.entries(files)) {
    // write-then-rename, so an append that dies midway leaves each file whole
    const dest = path.join(outDir, name);
    fs.writeFileSync(dest + ".tmp", content);
    fs.renameSync(dest + ".tmp", dest);
  }
}

function readBundleFiles(dir) {
  const files = {};
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.isFile() && !e.name.endsWith(".tmp")) files[e.name] = fs.readFileSync(path.join(dir, e.name));
  }
  return files;
}

function zipSkill(files, skillPath) {
  const root = path.basename(skillPath, path.extname(skillPath));
  const entries = Object.entries(files).sort(([a], [b]) => (a < b ? -1 : 1))
    .map(([name, content]) => ({ name: `${root}/${name}`, data: content }));
  fs.writeFileSync(skillPath, zipStore(entries));
}

// --------------------------------------------------------------------------- //
// CLI
// --------------------------------------------------------------------------- //

function parseArgs(argv) {
  const a = { corpus: null, out: "out/kb", name: "lexical-kb", ext: "txt,md,html,htm",
    targetChars: 0, minChars: 40, k1: 1.5, b: 0.75, source: "", zip: false,
    append: null, replace: false, given: new Set() };
  for (let i = 0; i < argv.length; i++) {
    const t = argv[i];
    if (t === "--zip") { a.zip = true; continue; }
    if (t === "--replace") { a.replace = true; continue; }
    if (!t.startsWith("--")) { a.corpus = t; continue; }
    const val = argv[++i];
    a.given.add(t);
    if (t === "--out") a.out = val;
    else if (t === "--name") a.name = val;
    else if (t === "--ext") a.ext = val;
    else if (t === "--target-chars") a.targetChars = Number(val);
    else if (t === "--min-chars") a.minChars = Number(val);
    else if (t === "--k1") a.k1 = Number(val);
    else if (t === "--b") a.b = Number(val);
    else if (t === "--source") a.source = val;
    else if (t === "--append") a.append = val;
  }
  return a;
}

function parseExts(ext) {
  return new Set(ext.split(",").map((e) => e.trim().replace(/^\./, "").toLowerCase()).filter(Boolean));
}

function maybeZip(a, files) {
  if (!a.zip) return;
  const skillPath = path.join(path.dirname(path.resolve(a.out)), `${a.name}.skill`);
  zipSkill(files, skillPath);
  console.log(`zipped -> ${skillPath} (${(fs.statSync(skillPath).size / 1024).toFixed(1)} KB)`);
}

function mainBuild(a) {
  const exts = parseExts(a.ext);
  const chunks = collectChunks(a.corpus, exts, a.targetChars, a.minChars);
  if (!chunks.length) { console.error(`no chunks produced from ${a.corpus} (exts=${[...exts]})`); return 1; }
  const build = { target_chars: a.targetChars, min_chars: a.minChars, ext: [...exts].join(",") };
  const index = buildIndex(chunks, a.k1, a.b, build);
  const files = bundleFiles(chunks, index, a.source || `${path.basename(a.corpus)} corpus`, a.name);

  writeBundle(a.out, files);
  const nFiles = new Set(chunks.map((c) => c.meta.source_path)).size;
  console.log(`built ${chunks.length} chunks from ${nFiles} files (target_chars=${a.targetChars}, ` +
    `avgdl=${index.avgdl.toFixed(0)} tokens, vocab=${Object.keys(index.postings).length}) -> ${a.out}`);
  maybeZip(a, files);
  return 0;
}

function mainAppend(a) {
  const src = a.append;
  if (/\.(skill|zip)$/i.test(src) || !fs.existsSync(path.join(src, "index.json"))) {
    console.error(`--append needs an unpacked bundle directory holding index.json; ` +
      `for a .skill file run: unzip ${src} -d DIR, then --append DIR/<bundle-name>`);
    return 1;
  }
  if (!a.given.has("--out")) a.out = src;
  if (!a.given.has("--name")) a.name = path.basename(path.resolve(a.out));

  const { index, chunks } = readBundle(src);
  // Chunk new files the way the bundle was built, unless a flag overrides it.
  const build = index.build || {};
  const targetChars = a.given.has("--target-chars") || build.target_chars === undefined ? a.targetChars : build.target_chars;
  const minChars = a.given.has("--min-chars") || build.min_chars === undefined ? a.minChars : build.min_chars;
  const ext = a.given.has("--ext") || build.ext === undefined ? a.ext : build.ext;
  // k1 and b are query-time parameters, so overriding them needs no reindexing.
  if (a.given.has("--k1")) index.params.k1 = a.k1;
  if (a.given.has("--b")) index.params.b = a.b;

  const exts = parseExts(ext);
  const newChunks = collectChunks(a.corpus, exts, targetChars, minChars);
  if (!newChunks.length) { console.error(`no chunks produced from ${a.corpus} (exts=${[...exts]})`); return 1; }

  let res;
  try {
    res = appendIndex(index, chunks, newChunks, { replace: a.replace, tokenizeFn: bundleTokenizer(src) });
  } catch (e) {
    console.error(`append failed: ${e.message}`);
    return 1;
  }

  const files = readBundleFiles(src);
  files["chunks.jsonl"] = res.chunks.map((ch) => JSON.stringify(ch)).join("\n") + "\n";
  files["index.json"] = JSON.stringify(res.index);
  if (files["SKILL.md"]) {
    const md = files["SKILL.md"].toString("utf8");
    const re = /(Corpus: [^\n]*\()\d+( chunks\)\.)/;
    if (re.test(md)) files["SKILL.md"] = md.replace(re, `$1${res.chunks.length}$2`);
    else console.error("warning: chunk count line not found in SKILL.md; left unchanged");
  }
  writeBundle(a.out, files);
  const nFiles = new Set(newChunks.map(sourceOf)).size;
  const repl = res.replacedFiles.length ? `, replaced ${res.replacedFiles.length} file(s) (${res.removed} old chunks)` : "";
  console.log(`appended ${res.added} chunks from ${nFiles} files${repl} -> ${res.index.N} chunks, ` +
    `avgdl=${res.index.avgdl.toFixed(0)} tokens, vocab=${Object.keys(res.index.postings).length} -> ${a.out}`);
  maybeZip(a, files);
  return 0;
}

function main(argv) {
  const a = parseArgs(argv);
  if (!a.corpus) {
    console.error("usage: node build_lexkb.js CORPUS_DIR [--out DIR] [--zip]\n" +
      "       node build_lexkb.js NEW_FILES_DIR --append BUNDLE_DIR [--replace] [--out DIR] [--zip]");
    return 1;
  }
  return a.append ? mainAppend(a) : mainBuild(a);
}

module.exports = { extractText, chunkText, collectChunks, buildIndex, appendIndex, readBundle, bundleFiles };

if (require.main === module) {
  process.exit(main(process.argv.slice(2)));
}

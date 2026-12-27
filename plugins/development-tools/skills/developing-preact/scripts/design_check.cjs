#!/usr/bin/env node
// design_check: render a page and report design faults (contrast, text size, headings, overlap) and
// generic-looking styling, with the rule engine of Impeccable (https://impeccable.style, Apache-2.0).
//
//   node design_check.cjs PAGE            an .html file, or a folder with an index.html
//     --root DIR     folder to serve as the site (default: the page's git repository, else the page's own folder)
//     --size WxH,..  window sizes to check (default: 1280x800,390x844)
//     --wait CSS     wait for this selector before checking (default: until the page shows something and stops changing)
//     --do JS        run this in the page first, to reach a state: "document.querySelector('.menu').click()"
//     --json         print the findings as JSON
//
// Exit 0: nothing to fix. 1: something to fix. 2: the page could not be checked: it stayed blank, one of its own modules
// or stylesheets did not load, or the engine did not finish (a heavy 3D scene can take over its 60 seconds).
//
// Why not `npx impeccable detect`:
//   - On source files it cannot see markup inside HTM templates: a test page with 8 faults gave 0 findings.
//   - On a URL it does not wait for the app, and it reports a blank page as clean. This script loads the page itself,
//     confirms that it rendered, and attaches the engine to it.
//   - `npx impeccable install` also adds hooks and 24 commands to the project. Only the engine is used here.
//
// The engine is a 31 MB program nobody here wrote. Its version and SHA-256 are pinned below, and it runs with no
// network and an empty environment: in claude-workspace's scripts/jail.sh where that exists, else under `unshare -n`.
// Where neither works it does not run.
// The page therefore has no network either. Vendored files work; data fetched from other sites does not arrive.

'use strict';
const { execFileSync, spawn, spawnSync } = require('child_process');
const crypto = require('crypto'), fs = require('fs'), http = require('http'), net = require('net'), os = require('os'), path = require('path');

const VERSION = '0.1.56';
// From skill/scripts/engine-checksums.txt in the impeccable npm package 4.13.21.
const SHA256 = {
  x64: 'b0e021ff30bc3d5d7547c1306a09a7ca20dd8fe4bab3c73b38943167cf98f839',
  arm64: '27acbcafb472b954e551dcfb718fa64f253c1d3c8c462c93f797eec962ac4671',
};
const HOME = `/tmp/jail/impeccable-${VERSION}`;
const JAIL = '/home/user/claude-workspace/scripts/jail.sh';
const NOBODY = 65534;

// Findings that make a page hard to read or use. Every other rule is a matter of taste or context.
const FIX = new Set(['low-contrast', 'gray-on-color', 'tiny-text', 'undersized-ui-text', 'tight-leading', 'all-caps-body',
  'skipped-heading', 'broken-image', 'script-error', 'content-hidden-at-rest', 'text-occlusion', 'text-overflow',
  'first-viewport-column-overflow', 'body-text-viewport-edge', 'cramped-padding', 'hover-layout-shift']);

class Unchecked extends Error {}

function parse(argv) {
  const opt = { page: null, root: null, size: '1280x800,390x844', wait: null, do: null, json: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--json') opt.json = true;
    else if (['--root', '--size', '--wait', '--do'].includes(a)) {
      if (i + 1 >= argv.length) throw new Unchecked(`${a} needs a value`);
      opt[a.slice(2)] = argv[++i];
    } else if (a.startsWith('-') || opt.page) throw new Unchecked(`unexpected argument ${a}`);
    else opt.page = a;
  }
  if (!opt.page) throw new Unchecked('usage: design_check.cjs PAGE [--root DIR] [--size WxH,..] [--wait CSS] [--do JS] [--json]');
  opt.sizes = opt.size.split(',').map(s => {
    const m = /^(\d+)x(\d+)$/.exec(s.trim());
    if (!m) throw new Unchecked(`--size wants WxH, got ${s}`);
    return { width: +m[1], height: +m[2] };
  });
  return opt;
}

const sha256 = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');

/** Path of the pinned engine, downloaded from the npm registry on first use. */
function engine() {
  const want = SHA256[process.arch];
  if (process.platform !== 'linux' || !want) throw new Unchecked(`no pinned engine for ${process.platform}-${process.arch}`);
  const bin = path.join(HOME, 'bin', 'impeccable');
  if (!fs.existsSync(bin)) {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'impeccable-')), name = `cli-linux-${process.arch}`;
    try {
      execFileSync('curl', ['-fsSL', '-o', `${tmp}/e.tgz`, `https://registry.npmjs.org/@impeccable/${name}/-/${name}-${VERSION}.tgz`], { stdio: ['ignore', 'ignore', 'inherit'] });
      execFileSync('tar', ['-xzf', `${tmp}/e.tgz`, '-C', tmp, 'package/bin/impeccable']);
      if (sha256(`${tmp}/package/bin/impeccable`) !== want) throw new Unchecked('the downloaded engine does not match its pinned SHA-256');
      fs.mkdirSync(path.dirname(bin), { recursive: true });
      fs.copyFileSync(`${tmp}/package/bin/impeccable`, bin);
      fs.chmodSync(bin, 0o755);
    } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
  }
  if (sha256(bin) !== want) throw new Unchecked(`${bin} does not match its pinned SHA-256; delete it and run again`);
  return bin;
}

const works = (cmd, args) => spawnSync(cmd, args, { stdio: 'ignore' }).status === 0;
// A new network namespace starts with its loopback interface down; raise it so the browser can reach the local server.
const LO_UP = `import fcntl, socket, struct
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
f = struct.unpack("16sH14x", fcntl.ioctl(s, 0x8913, struct.pack("16sH14x", b"lo", 0)))[1]
fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", f | 1))`;

/** Command that runs `inner` with no network and no inherited environment. */
function isolated(cwd, env, inner) {
  if (fs.existsSync(JAIL)) return ['sh', [JAIL, '-C', cwd, ...Object.entries(env).flatMap(([k, v]) => ['-e', `${k}=${v}`]), '--', ...inner]];
  const clean = ['env', '-i', `PATH=${process.env.PATH}`, 'LANG=C.UTF-8', ...Object.entries(env).map(([k, v]) => `${k}=${v}`), ...inner];
  const flags = [['-n'], ['-rn']].find(f => works('unshare', [...f, 'true']));
  if (!flags) throw new Unchecked('cannot cut the network (`unshare -n` failed), so the engine did not run');
  return ['unshare', [...flags, 'sh', '-c', 'python3 -I -c "$1" || exit 125; shift; exec "$@"', '_', LO_UP, ...clean]];
}

/** Top folder of the git repository that holds `file`, or null. */
function repoOf(file) {
  const r = spawnSync('git', ['-C', path.dirname(file), 'rev-parse', '--show-toplevel'], { encoding: 'utf8' });
  return r.status === 0 ? r.stdout.trim() : null;
}

/** Whether any user can read `dir`, judged from the permission bits on it and on the folders above it. */
function isPublic(dir) {
  if ((fs.statSync(dir).mode & 0o5) !== 0o5) return false;
  for (let d = path.dirname(dir); ; d = path.dirname(d)) {
    if (!(fs.statSync(d).mode & 0o1)) return false;
    if (d === path.dirname(d)) return true;
  }
}

function outer(argv) {
  const opt = parse(argv);
  let page = path.resolve(opt.page);
  if (fs.existsSync(page) && fs.statSync(page).isDirectory()) page = path.join(page, 'index.html');
  if (!fs.existsSync(page)) throw new Unchecked(`no such page: ${page}`);
  const root = path.resolve(opt.root || repoOf(page) || path.dirname(page)), rel = path.relative(root, page);
  if (rel.startsWith('..')) throw new Unchecked(`${page} is not inside --root ${root}`);
  let playwright;
  try { playwright = path.dirname(require.resolve('playwright/package.json')); } catch { throw new Unchecked('needs Playwright for Node: npm install -g playwright'); }

  const bin = engine();
  const run = fs.mkdtempSync(path.join(HOME, 'run-'));
  try {
    // jail.sh runs as `nobody`, which cannot read a private folder, so it gets a copy of one.
    const site = isPublic(root) ? root : `${run}/site`;
    if (site !== root) fs.cpSync(root, site, { recursive: true, dereference: true, filter: f => f === root || !['node_modules', '.git'].includes(path.basename(f)) });
    fs.copyFileSync(__filename, `${run}/design_check.cjs`);
    if (process.getuid() === 0) execFileSync('chown', ['-R', `${NOBODY}:${NOBODY}`, run]);
    const env = { HOME: run, TMPDIR: '/tmp', NODE_PATH: path.dirname(playwright) };
    if (process.env.PLAYWRIGHT_BROWSERS_PATH) env.PLAYWRIGHT_BROWSERS_PATH = process.env.PLAYWRIGHT_BROWSERS_PATH;
    const job = JSON.stringify({ bin, site, rel: rel.split(path.sep).join('/'), sizes: opt.sizes, wait: opt.wait, do: opt.do });
    const [cmd, args] = isolated(run, env, [process.execPath, `${run}/design_check.cjs`, '--inside', job]);
    const r = spawnSync(cmd, args, { encoding: 'utf8', maxBuffer: 1 << 28, timeout: 120000 * opt.sizes.length });
    if (r.error) throw new Unchecked(r.error.message);
    const line = r.stdout.split('\n').find(l => l.startsWith('{"views"'));
    if (!line) throw new Unchecked((r.stderr || r.stdout || `exit ${r.status}`).trim().slice(0, 1500));
    return report(JSON.parse(line).views, opt);
  } finally { fs.rmSync(run, { recursive: true, force: true }); }
}

/** Print findings grouped by rule, across window sizes; return the exit status. */
function report(views, opt) {
  const rules = new Map();
  for (const v of views) for (const f of v.findings) {
    if (!rules.has(f.antipattern)) rules.set(f.antipattern, { rule: f.antipattern, fix: false, advice: f.description, seen: {}, examples: new Set() });
    const r = rules.get(f.antipattern);
    r.fix ||= FIX.has(f.antipattern) && f.severity !== 'advisory';
    r.seen[v.size] = (r.seen[v.size] || 0) + 1;
    if (f.snippet) r.examples.add(f.snippet);
  }
  const list = [...rules.values()].map(r => ({ ...r, examples: [...r.examples] })).sort((a, b) => b.fix - a.fix || a.rule.localeCompare(b.rule));
  const blocked = views.some(v => v.blocked), fix = list.filter(r => r.fix).length, status = blocked ? 2 : fix ? 1 : 0;
  if (opt.json) {
    console.log(JSON.stringify({ status, views: views.map(({ size, blocked, errors }) => ({ size, blocked, errors })), rules: list }, null, 1));
    return status;
  }
  for (const v of views) if (v.blocked) console.log(`NOT CHECKED at ${v.size}: ${v.blocked}`);
  for (const e of new Set(views.flatMap(v => v.errors))) console.log(`page error: ${e}`);
  for (const r of list) {
    console.log(`${r.fix ? 'FIX  ' : 'judge'} ${r.rule}  (${Object.entries(r.seen).map(([s, n]) => `${n} at ${s}`).join(', ')})`);
    for (const x of r.examples.slice(0, 3)) console.log(`        ${x.slice(0, 160)}`);
    if (r.examples.length > 3) console.log(`        and ${r.examples.length - 3} more`);
  }
  if (!blocked) console.log(`${fix} rule(s) to fix, ${list.length - fix} to judge`);
  return status;
}

const TYPES = { html: 'text/html', js: 'text/javascript', mjs: 'text/javascript', css: 'text/css', json: 'application/json', svg: 'image/svg+xml', wasm: 'application/wasm', png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', woff2: 'font/woff2' };

function serve(site) {
  const server = http.createServer((req, res) => {
    let f = path.join(site, decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
    if (!f.startsWith(site) || !fs.existsSync(f)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'content-type': TYPES[path.extname(f).slice(1)] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  return new Promise(ok => server.listen(0, '127.0.0.1', () => ok(server)));
}

const freePort = () => new Promise(ok => { const s = net.createServer().listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => ok(port)); }); });

/** In the page: true once it shows something and its DOM has been still for 600 ms (or 12 s have passed), false if it is still blank then. */
const settled = () => new Promise(ok => {
  const shows = () => document.body.innerText.trim().length > 0
    || [...document.body.querySelectorAll('canvas,img,svg,video,button,input')].some(e => e.getBoundingClientRect().width > 1);
  const began = performance.now();
  let last = began;
  const seen = new MutationObserver(() => { last = performance.now(); });
  seen.observe(document.body, { subtree: true, childList: true, characterData: true });
  const poll = setInterval(() => {
    const now = performance.now(), up = shows();
    if ((up && now - last > 600) || now - began > 12000) { clearInterval(poll); seen.disconnect(); ok(up); }
  }, 100);
});

/** Attach the engine to an open page and return its findings. */
function scan(bin, port, targetId) {
  return new Promise((ok, fail) => {
    let out = '', err = '';
    const p = spawn(bin, ['detect', '--cdp', String(port), '--target', targetId, '--json', '--no-config'], { timeout: 60000 });
    p.stdout.on('data', d => { out += d; });
    p.stderr.on('data', d => { err += d; });
    p.on('error', fail);
    p.on('close', (code, signal) => {
      // 0 is clean and 2 is findings; anything else means that the engine did not finish.
      if (code !== 0 && code !== 2) return fail(new Error(signal ? 'the engine took over 60 s' : err.trim().slice(0, 400) || `engine exit ${code}`));
      ok(JSON.parse(out).map(({ antipattern, description, severity, snippet }) => ({ antipattern, description, severity, snippet })));
    });
  });
}

async function inside(job) {
  const { chromium } = require('playwright'), server = await serve(job.site), port = await freePort();
  const at = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({ args: [`--remote-debugging-port=${port}`, '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const views = [];
  for (const size of job.sizes) {
    const view = { size: `${size.width}x${size.height}`, blocked: null, errors: [], findings: [] }, phone = size.width < 600;
    views.push(view);
    const ctx = await browser.newContext({ viewport: size, isMobile: phone, hasTouch: phone });
    try {
      const page = await ctx.newPage();
      page.on('pageerror', e => view.errors.push(String(e).split('\n')[0]));
      const lost = [];
      page.on('response', r => {
        if (r.status() < 400 || !r.url().startsWith(at) || r.url().endsWith('/favicon.ico')) return;
        view.errors.push(`${r.status()} ${r.url().slice(at.length)}`);
        if (['script', 'stylesheet'].includes(r.request().resourceType())) lost.push(r.url());
      });
      await page.goto(`${at}/${job.rel}`, { waitUntil: 'load', timeout: 30000 });
      if (job.wait) await page.waitForSelector(job.wait, { timeout: 15000 });
      const up = await page.evaluate(settled);
      // A missing classic <script src> stops only itself. A missing module stops everything that imports it.
      const classic = await page.evaluate(() => [...document.querySelectorAll('script[src]:not([type=module])')].map(s => s.src));
      const needed = lost.filter(u => !classic.includes(u)).map(u => u.slice(at.length));
      if (needed.length) throw new Error(`did not load: ${[...new Set(needed)].join(', ')} (is --root right?)`);
      if (!up) throw new Error('the page is blank');
      if (job.do) { await page.evaluate(job.do); await page.evaluate(settled); }
      const { targetInfo } = await (await ctx.newCDPSession(page)).send('Target.getTargetInfo');
      view.findings = await scan(job.bin, port, targetInfo.targetId);
    } catch (e) { view.blocked = e.message.split('\n')[0]; } finally { await ctx.close(); }
  }
  await browser.close();
  server.close();
  process.stdout.write(`${JSON.stringify({ views })}\n`);
}

if (process.argv[2] === '--inside') inside(JSON.parse(process.argv[3])).catch(e => { console.error(e.message); process.exitCode = 2; });
else {
  try { process.exitCode = outer(process.argv.slice(2)); } catch (e) {
    console.error(`design_check: ${e.message}`);
    process.exitCode = 2;
  }
}

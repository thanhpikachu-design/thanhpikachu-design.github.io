// Opens every page of the built site at phone, tablet and desktop widths and reports:
//   overflow   the page scrolls sideways, or a piece of text sticks out of its box
//   stub       one short word left alone on the last line (last line under a fifth of the widest line)
//   picture    a picture that did not load
// Also saves full-page screenshots to look at.
//
//   node _src/check_pages.cjs                      checks http://127.0.0.1:8191 (python -m http.server 8191 in this folder)
//   node _src/check_pages.cjs https://thanhpikachu-design.github.io  shots=C:/somewhere
//   node _src/check_pages.cjs vn                   the same, as a visitor in Vietnam sees the site (notice in place of the games)
//   node _src/check_pages.cjs vn catalogue         the English catalogue with Vietnam link filtering
// The browser is set up as a visitor abroad (English, New York, country lookup answers US), so the result does not
// depend on where this machine is. With vn it is set up as a visitor in Vietnam.
//
// Playwright is taken from a game project that already has it (ArrowPuzzle/web, FlapwingRally, ZoPop, CaroNhaMinh).
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const workspace = path.resolve(root, '..');
let chromium;
for (const dir of ['ArrowPuzzle/web', 'FlapwingRally', 'ZoPop', 'CaroNhaMinh']) {
  try { ({ chromium } = require(path.join(workspace, dir, 'node_modules', 'playwright'))); break; } catch { /* next */ }
}
if (!chromium) { console.error('Playwright not found in the game projects'); process.exit(2); }

const args = process.argv.slice(2);
const base = (args.find(a => a.startsWith('http')) || 'http://127.0.0.1:8191').replace(/\/$/, '');
const shotsArg = args.find(a => a.startsWith('shots='));
const shots = shotsArg ? shotsArg.slice(6) : path.join(require('os').tmpdir(), 'studio-site-shots');
const vn = args.includes('vn');
const catalogue = args.includes('catalogue');
const who = vn ? { locale: 'vi-VN', timezoneId: 'Asia/Ho_Chi_Minh' } : { locale: 'en-US', timezoneId: 'America/New_York' };
const local = /\/\/(localhost|127\.0\.0\.1)/.test(base);        // on localhost the gate is off unless the address asks for it
const query = new URLSearchParams();
if (local) query.set('vn', 'auto');
if (catalogue) query.set('view', 'en');
const widths = [360, 390, 768, 1024, 1280];
const shotWidths = [390, 1280];

const pages = [];
(function walk(dir) {
  for (const name of fs.readdirSync(dir)) {
    if (['.git', '_src', 'assets', '.well-known'].includes(name)) continue;
    const full = path.join(dir, name);
    if (fs.statSync(full).isDirectory()) walk(full);
    else if (name === 'index.html') pages.push('/' + path.relative(root, dir).split(path.sep).join('/') + (dir === root ? '' : '/'));
  }
})(root);
pages.sort();

const measure = () => {
  const out = { overflow: [], stub: [], picture: [] };
  const vw = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > vw + 1) out.overflow.push(`page is ${document.documentElement.scrollWidth}px wide in a ${vw}px window`);
  const label = el => `${el.tagName.toLowerCase()}${el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''} "${el.textContent.trim().replace(/\s+/g, ' ').slice(0, 60)}"`;
  const scrollers = el => { for (let p = el.parentElement; p; p = p.parentElement) if (/(auto|scroll|hidden|clip)/.test(getComputedStyle(p).overflowX)) return true; return false; };
  for (const el of document.querySelectorAll('h1,h2,h3,p,li,dt,dd,a,span,b,small')) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || el.classList.contains('skip')) continue;
    if ((r.right > vw + 1 || r.left < -1) && !scrollers(el)) out.overflow.push(`sticks out: ${label(el)}`);
    if (el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX === 'visible' && getComputedStyle(el).display !== 'inline') out.overflow.push(`text wider than its box: ${label(el)}`);
  }
  const range = document.createRange();
  for (const el of document.querySelectorAll('h1,h2,h3,p,li,dd,.btn,.chip,.arrow')) {
    if (el.querySelector('p,ul,h3,img,div')) continue;                 // only leaf text blocks
    if ([...el.children].some(c => getComputedStyle(c).display === 'block')) continue;   // a label over a value is not a sentence
    if (!el.textContent.trim()) continue;
    range.selectNodeContents(el);
    const lines = [];
    for (const r of range.getClientRects()) {
      if (!r.width) continue;
      const line = lines.find(l => Math.abs(l.y - r.y) < r.height / 2);
      if (line) { line.a = Math.min(line.a, r.left); line.b = Math.max(line.b, r.right); } else lines.push({ y: r.y, a: r.left, b: r.right });
    }
    const wide = lines.map(l => l.b - l.a);
    if (wide.length > 1 && wide.at(-1) < 0.2 * Math.max(...wide.slice(0, -1))) out.stub.push(label(el));
  }
  for (const im of document.images) if (!im.complete || !im.naturalWidth) out.picture.push(im.currentSrc || im.src);
  return out;
};

(async () => {
  fs.mkdirSync(shots, { recursive: true });
  const browser = await chromium.launch({channel: 'chrome'});
  let bad = 0, layouts = 0;
  for (const width of widths) {
    const ctx = await browser.newContext({ viewport: { width, height: width < 700 ? 800 : 900 }, deviceScaleFactor: 1, ...who });
    await ctx.route('https://www.cloudflare.com/cdn-cgi/trace', r => r.fulfill({ contentType: 'text/plain', headers: { 'access-control-allow-origin': '*' }, body: `loc=${vn ? 'VN' : 'US'}\n` }));
    const page = await ctx.newPage();
    for (const p of pages) {
      const response = await page.goto(base + p + (query.size ? `?${query}` : ''), { waitUntil: 'load' });
      if (!response.ok()) throw new Error(`${p}: HTTP ${response.status()}`);
      await page.waitForFunction(() => !document.documentElement.classList.contains('vnw'));
      await page.evaluate(async () => {
        for (const im of document.images) im.loading = 'eager';
        await Promise.all([...document.images].map(im => im.complete ? 0 : new Promise(r => { im.onload = im.onerror = r; })));
        await Promise.all([...document.images].map(im => im.decode().catch(() => 0)));     // painted, not only fetched
        await document.fonts.ready;
      });
      const res = await page.evaluate(measure);
      layouts++;
      for (const kind of Object.keys(res)) for (const line of [...new Set(res[kind])]) { bad++; console.log(`${kind.padEnd(8)} ${String(width).padStart(4)}px ${p}  ${line}`); }
      if (shotWidths.includes(width)) {
        const name = (p === '/' ? 'home' : p.replace(/^\/|\/$/g, '').replace(/\//g, '_')) + `${vn ? '_vn' : ''}${catalogue ? '_catalogue' : ''}_${width}.png`;
        await page.screenshot({ path: path.join(shots, name), fullPage: true });
      }
    }
    await ctx.close();
  }
  await browser.close();
  console.log(`${pages.length} pages x ${widths.length} widths = ${layouts} layouts, ${bad} problems. Screenshots: ${shots}`);
  process.exit(bad ? 1 : 0);
})();

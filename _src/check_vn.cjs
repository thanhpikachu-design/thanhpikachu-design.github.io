// Checks that the site keeps its games away from visitors in Vietnam, and shows them to everyone else.
//
//   node _src/check_vn.cjs                    against http://127.0.0.1:8191 (python -m http.server 8191 in this folder)
//   node _src/check_vn.cjs https://thanhpikachu-design.github.io
//
// Each case sets the browser up as one kind of visitor (language, time zone, what the country lookup answers)
// and opens the home page, a game page and a text page. On localhost the gate only runs with ?vn=auto.
// Expected "games": the games are on the page. Expected "notice": no game, no Playgama or play link is left in
// the page, and the notice is on screen.
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const workspace = path.resolve(root, '..');
let chromium;
for (const dir of ['ArrowPuzzle/web', 'FlapwingRally', 'ZoPop', 'CaroNhaMinh']) {
  try { ({ chromium } = require(path.join(workspace, dir, 'node_modules', 'playwright'))); break; } catch { /* next */ }
}
if (!chromium) { console.error('Playwright not found in the game projects'); process.exit(2); }

const base = (process.argv.slice(2).find(a => a.startsWith('http')) || 'http://127.0.0.1:8191').replace(/\/$/, '');
const local = /\/\/(localhost|127\.0\.0\.1)/.test(base);
const games = fs.readdirSync(path.join(root, 'games')).sort();
const game = games[0];
const NOTICE = 'Chúng tôi không phát hành game tại Việt Nam';

// first: what Cloudflare answers, second: what country.is answers. null = the service is down.
const cases = [
  { name: 'visitor abroad',                        locale: 'en-US', tz: 'America/New_York',  first: 'US', second: 'US', want: 'games' },
  { name: 'browser set to Vietnamese',             locale: 'vi-VN', tz: 'America/New_York',  first: 'US', second: 'US', want: 'notice' },
  { name: 'Vietnamese second in the language list', locale: 'en-US', langs: ['en-US', 'vi'], tz: 'Europe/Paris', first: 'FR', second: 'FR', want: 'notice' },
  { name: 'clock set to Vietnam',                  locale: 'en-US', tz: 'Asia/Ho_Chi_Minh',  first: 'US', second: 'US', want: 'notice' },
  { name: 'Vietnam IP and foreign clock',          locale: 'en-US', tz: 'America/New_York',  first: 'VN', second: 'VN', want: 'notice', checkPending: true },
  { name: 'Thailand, same clock as Vietnam',       locale: 'en-US', tz: 'Asia/Bangkok',      first: 'TH', second: 'TH', want: 'games' },
  { name: 'first lookup down, second says Vietnam', locale: 'en-US', tz: 'Europe/Paris',     first: null, second: 'VN', want: 'notice' },
  { name: 'first lookup gives unknown country',    locale: 'en-US', tz: 'Europe/Paris',     first: 'XX', second: 'VN', want: 'notice' },
  { name: 'both lookups down',                     locale: 'en-US', tz: 'Europe/Paris',      first: null, second: null, want: 'games' },
];

const look = notice => {
  const d = document.documentElement, shown = el => !!el && getComputedStyle(el).display !== 'none' && el.getClientRects().length > 0;
  const links = [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'));     // as written, so "#main" is not read as this page's own address
  const body = document.body.innerText;
  return {
    vn: d.classList.contains('vn'), waiting: d.classList.contains('vnw'),
    left: document.querySelectorAll('.novn').length,                         // nodes the gate should have taken out
    sections: [...document.querySelectorAll('.show, .g-hero, .wall')].filter(shown).length,
    gameLinks: links.filter(h => /playgama|-privacy\/|\/play\/|\/games\/|workers\.dev|#games$/.test(h)).length,
    notice: body.includes(notice),
  };
};

(async () => {
  const browser = await chromium.launch();
  let bad = 0;
  const fail = (what) => { bad++; console.log('  FAIL ' + what); };
  for (const c of cases) {
    const ctx = await browser.newContext({ locale: c.locale, timezoneId: c.tz, viewport: { width: 1280, height: 900 } });
    if (c.langs) await ctx.addInitScript(l => Object.defineProperty(navigator, 'languages', { get: () => l }), c.langs);
    const cors = { 'access-control-allow-origin': '*' };
    let releaseLookup;
    const pendingLookup = c.checkPending && new Promise(resolve => { releaseLookup = resolve; });
    await ctx.route('https://www.cloudflare.com/cdn-cgi/trace', async r => {
      await pendingLookup;
      return c.first ? r.fulfill({ contentType: 'text/plain', headers: cors, body: `fl=1\nloc=${c.first}\ntls=1\n` }) : r.abort();
    });
    await ctx.route('https://api.country.is/', r => c.second ? r.fulfill({ contentType: 'application/json', headers: cors, body: JSON.stringify({ country: c.second }) }) : r.abort());
    const page = await ctx.newPage();
    const got = [];
    for (const p of ['/', `/games/${game}/`, '/about/']) {
      const res = await page.goto(base + p + (local ? '?vn=auto' : ''), { waitUntil: 'domcontentloaded' });
      if (!res.ok()) fail(`${p}: HTTP ${res.status()}`);
      if (c.checkPending && p === '/') {
        const pending = await page.locator('.wall a').first().evaluate(link => ({
          waiting: document.documentElement.classList.contains('vnw'),
          hidden: getComputedStyle(link).visibility === 'hidden',
        }));
        if (!pending.waiting || !pending.hidden) fail('game visible before the IP lookup finishes');
        releaseLookup();
      }
      await page.waitForFunction(() => !document.documentElement.classList.contains('vnw'), null, { timeout: 6000 });
      await page.waitForLoadState('load'); // the notice is hidden by the stylesheet on unrestricted pages
      const r = await page.evaluate(look, NOTICE);
      got.push(r);
      const where = `${c.name}, ${p}`;
      if (r.waiting) fail(`${where}: the page is still waiting for the country`);
      if (c.want === 'notice') {
        if (!r.vn) fail(`${where}: not treated as Vietnam`);
        if (r.left) fail(`${where}: ${r.left} hidden game blocks are still in the page`);
        if (r.sections) fail(`${where}: ${r.sections} game sections on screen`);
        if (r.gameLinks) fail(`${where}: ${r.gameLinks} links to games are still in the page`);
        if (!r.notice) fail(`${where}: the notice is not on screen`);
      } else {
        if (r.vn) fail(`${where}: treated as Vietnam`);
        if (r.notice) fail(`${where}: the Vietnam notice is on screen`);
        if (p !== '/about/' && !r.sections) fail(`${where}: no game on screen`);
      }
    }
    console.log(`${c.want.padEnd(6)} ${c.name}: ` + got.map(r => `${r.vn ? 'vn' : 'open'}/${r.sections} sections/${r.gameLinks} game links`).join(' | '));
    await ctx.close();
  }
  // The Vietnamese pages are built without the games: nothing to hide, nothing to find in the source either.
  const ctx = await browser.newContext({ locale: 'en-US', timezoneId: 'America/New_York' });
  const page = await ctx.newPage();
  for (const p of ['/vi/', '/vi/about/', '/vi/terms/']) {
    const res = await page.goto(base + p, { waitUntil: 'load' });
    if (!res.ok()) fail(`${p}: HTTP ${res.status()}`);
    const html = await res.text();
    const r = await page.evaluate(look, NOTICE);
    const inSource = (html.match(/playgama|\/play\/|class="show|class="wall/g) || []).length;
    if (inSource) fail(`${p}: ${inSource} traces of the games in the page source`);
    if (!r.notice) fail(`${p}: the notice is not on screen`);
    if (r.gameLinks) fail(`${p}: ${r.gameLinks} links to games`);
    console.log(`notice ${p}: ${inSource} traces of games in the source, ${r.gameLinks} game links, notice ${r.notice ? 'shown' : 'MISSING'}`);
  }
  await page.goto(base + '/vi/', { waitUntil: 'load' });
  await page.getByRole('link', { name: 'Xem điều khoản' }).click();
  if (!await page.locator('#vietnam').isVisible() || new URL(page.url()).hash !== '#vietnam') {
    fail('the notice does not link to the Vietnam section of the terms');
  }
  for (const slug of games) {
    const res = await page.goto(`${base}/vi/games/${slug}/`, { waitUntil: 'load' });
    if (res.status() !== 404) fail(`/vi/games/${slug}/ still answers ${res.status()}`);
    console.log(`notice /vi/games/${slug}/: answers ${res.status()}`);
  }
  await browser.close();
  console.log(bad ? `${bad} problems` : 'Vietnam gate: all cases pass');
  process.exit(bad ? 1 : 0);
})();

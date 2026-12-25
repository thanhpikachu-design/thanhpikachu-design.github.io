/* Films on the site: node StudioWebsite/_src/check_film.mjs [address] [folder for pictures]
   The silent loop must run while it is on screen and stop when it is not, the button must play the whole film with sound,
   and the box must return to the loop at the end. Needs a test server like check_pages.cjs, or give the live address. */
import {pathToFileURL, fileURLToPath} from 'node:url'; import {join, dirname} from 'node:path'; import {readdirSync} from 'node:fs';
const here = dirname(fileURLToPath(import.meta.url)), {chromium} = await import(pathToFileURL(join(here, '../../.agents/skills/game-web-nhieu-cong/scripts/chrome_an.mjs')));
const site = (process.argv[2] || 'http://127.0.0.1:8191').replace(/\/$/, ''), pics = process.argv[3], slugs = readdirSync(join(here, '../assets/video')).filter(x => !process.argv[4] || process.argv[4].split(',').includes(x));   // third argument: only these games
const b = await chromium.launch({channel: 'chrome', headless: true}); let bad = 0; const sleep = t => new Promise(r => setTimeout(r, t));
const say = (ok, ...a) => { if (!ok) bad++; console.log(ok ? 'ok  ' : 'FAIL', ...a); };
for (const [w, h, s] of [[1280, 800, 1], [390, 844, 2]]) {
  const p = await (await b.newContext({viewport: {width: w, height: h}, deviceScaleFactor: s, isMobile: w < 600, hasTouch: w < 600})).newPage(), errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('response', r => r.status() >= 400 && errs.push(r.status() + ' ' + r.url()));
  for (const slug of slugs) for (const path of ['/#' + slug, '/vi/#' + slug, `/games/${slug}/`, `/vi/games/${slug}/`]) {
    const at = path.includes('#') ? `#${slug} .film` : '.film', name = `${w} ${path}`, v = () => p.$eval(at + ' video', v => ({t: v.currentTime, stop: v.paused, mute: v.muted, src: v.currentSrc.split('/').pop(), len: v.duration, w: v.videoWidth, bars: v.controls}));
    await p.goto(site + path, {waitUntil: 'load'}); await p.$eval(at, x => x.scrollIntoView({block: 'center', behavior: 'instant'})); await sleep(2600);
    let a = await v(); say(!a.stop && a.t > .8 && a.mute && a.src === 'doan.mp4', name, 'loop runs', a.t.toFixed(1) + 's');
    const fit = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); say(fit <= 0, name, 'nothing sticks out', fit);
    if (pics) await p.screenshot({path: join(pics, `film_${w}_${path.replace(/\W+/g, '_')}.png`)});
    await p.click(at + ' .film-go'); await sleep(2200); a = await v(); say(!a.stop && a.t > .6 && !a.mute && a.src === 'phim.mp4' && a.bars, name, 'whole film with sound', a.t.toFixed(1) + '/' + a.len.toFixed(0) + 's');
    if (pics && path === '/#' + slug) await p.screenshot({path: join(pics, `film_${w}_on.png`)});
    await p.$eval(at + ' video', v => { v.dispatchEvent(new Event('ended')); }); await sleep(1500); a = await v(); say(!a.stop && a.mute && a.src === 'doan.mp4', name, 'back to the loop');
    await p.evaluate(() => scrollTo({top: document.body.scrollHeight, behavior: 'instant'})); await sleep(500); a = await v(); say(a.stop, name, 'stops off screen');
  }
  say(!errs.length, w, 'page errors', errs.slice(0, 3).join(' | '));
}
await b.close(); console.log(bad ? bad + ' FAIL' : 'all ok'); process.exit(bad ? 1 : 0);

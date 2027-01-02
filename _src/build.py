#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds the studio site served at https://thanhpikachu-design.github.io/ (this repository, branch main, folder /).

    python _src/build.py                      render every page from _src/data (fast, no network)
    python _src/build.py --refresh            first re-read each game's store listing and pictures
    python _src/build.py --refresh room-sort-cat arrow-cove      ... only these games
    python _src/build.py --check              ask Google Play and the game pages which links are live
    python _src/build.py --links              check every link and picture of the built pages
    python _src/build.py --verify             after pushing: compare the live site with this folder

Games, their order and their links are in _src/games.json. The words of the site are in _src/site_copy.py,
the look is in _src/style.css. Never edit the generated HTML by hand: it is written again on every run.
Files this script never touches: ads.txt, app-ads.txt, dem.js, .well-known/, .nojekyll.
"""
import argparse
import datetime
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent              # the repository = the served site
WORKSPACE = ROOT.parent        # the "Android App" folder that holds every game
sys.path.insert(0, str(SRC))
import site_copy as C          # noqa: E402

LANGS = ("en", "vi")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PLAY = "https://play.google.com/store/apps/details?id="
ADS_LIVE = (SRC / "ADSENSE_LIVE").exists()   # create this empty file once AdSense has approved the site
GENERATED_DIRS = ("games", "vi", "about", "contact", "privacy", "terms")
e = html.escape

# ------------------------------------------------------------------------------------------------ Vietnam
# Visitors in Vietnam get a notice by default. Choosing English lets them browse the catalogue without play links.
#   games.json   "vn": "show"  on a game that is public on Google Play in Vietnam: it is shown there again, and the
#                              games without it stay hidden. Never on a new game, see guard().
#                "vn": "hide"  on an app that must stay away from Vietnam too (apps that use location).
#   Default: games are hidden in Vietnam, apps are shown.
# English pages decide in the browser (script below). Vietnamese pages are built without the hidden games.
VN_NONE = True      # set in render(): no featured game may be shown in Vietnam


def in_vn(g):
    """True when this game or app may be shown to visitors in Vietnam."""
    return not g.get("noVi") and g.get("vn", "show" if g.get("tier") == "app" else "hide") == "show"


def nv(g, lang):
    if lang == "vi" or in_vn(g):
        return ""
    return " vn-restricted" if g.get("noVi") or g.get("vn") == "hide" else " novn"


# Runs before first paint. IP country takes precedence. The Vietnam timezone is used if both lookups fail.
# Keep game links out of view while looking up the connection and cache a valid answer per tab.
# On localhost the check is off, so the whole site can be previewed from Vietnam: ?vn=1 shows the Vietnam view,
# ?vn=auto runs the real check (used by _src/check_vn.cjs).
VN_GATE = r"""<script>
(async function () {
  const classes = document.documentElement.classList;
  const params = new URLSearchParams(location.search);
  let english = params.get('view') === 'en' || params.get('lbadmin') === '1';
  let country;
  try {
    if (english) sessionStorage.setItem('lbu_view', 'en');
    english = sessionStorage.getItem('lbu_view') === 'en';
    country = sessionStorage.getItem('lbu_c');
  } catch {}
  function showNotice() {
    classes.add('vn');
    if (english) classes.add('vn-en');
    const selectors = english ? '.vn-restricted' : '.novn, .vn-restricted';
    const removeGames = () => document.querySelectorAll(selectors).forEach(node => node.remove());
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', removeGames, { once: true });
    } else {
      removeGames();
    }
  }
  if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) {
    const preview = params.get('vn');
    if (preview === '1') return showNotice();
    if (preview !== 'auto' && !english) return;
  }
  const isCountry = value => typeof value === 'string' && /^[A-Z]{2}$/.test(value) && value !== 'XX';
  if (country === 'VN') return showNotice();
  if (isCountry(country)) return;

  async function lookup(url, readCountry) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 1500);
    try {
      const response = await fetch(url, { cache: 'no-store', signal: controller.signal });
      if (!response.ok) return;
      const value = await readCountry(response);
      if (isCountry(value)) return value;
    } catch {
      // Try the other service or leave the country unknown.
    } finally {
      clearTimeout(timeout);
    }
  }
  classes.add('vnw');
  try {
    country = await lookup('https://www.cloudflare.com/cdn-cgi/trace', async response => {
      const entry = (await response.text()).match(/^loc=([A-Z]{2})$/m);
      return entry && entry[1];
    });
    if (!country) {
      country = await lookup('https://api.country.is/', async response => (await response.json()).country);
    }
    if (country) {
      try { sessionStorage.setItem('lbu_c', country); } catch {}
    }
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (country === 'VN' || (!country && /^Asia\/(Ho_Chi_Minh|Saigon)$/.test(timezone))) showNotice();
  } finally {
    classes.remove('vnw');
  }
})();
</script>
"""


def vn_hero(lang, path="", *, catalogue=True):
    """What a visitor in Vietnam gets in place of the games."""
    v = C.T["vi"]
    en = ""
    english = ""
    if lang == "en":
        en = f'\n<p class="lead" lang="en">{e(tie(C.T["en"]["vn_p"]))}</p>'
        href = "/" + (path if catalogue else "") + "?view=en"
        english = f'<a class="btn play" href="{href}" lang="en">{e(C.T["en"]["vn_browse"])}</a>'
    hidden_for_catalogue = " vn-default" if catalogue else ""
    return f"""<section class="hero vnonly{hidden_for_catalogue}"><div class="wrap">
<h1 lang="vi">{e(v['vn_h1'])}</h1>
<p class="h1b" lang="vi">{e(v['vn_sub'])}</p>
<p class="lead" lang="vi">{e(tie(v['vn_p']))}</p>{en}
<p class="vn-go">{english}<a class="btn line" href="/vi/terms/#vietnam" lang="vi">{e(v['vn_terms'])}</a></p>
</div></section>"""


def say(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------------------------------------ data
def load_config():
    return json.loads((SRC / "games.json").read_text(encoding="utf-8"))


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:            # plain write: OneDrive breaks write-then-rename
        f.write(text.encode("utf-8"))


def listing_texts(store_dir):
    """English and Vietnamese title, short and full description from a game's store listing file."""
    out = {}
    aso = read_json(store_dir / "aso_store_listings_18_languages.json", None)
    if isinstance(aso, list):
        for it in aso:
            code = it.get("playConsoleCode") or it.get("locale") or ""
            lang = {"en-US": "en", "vi": "vi"}.get(code)
            if lang:
                out[lang] = {"title": it.get("title", "").strip(), "short": it.get("shortDescription", "").strip(),
                             "full": it.get("fullDescription", "").strip()}
    return out


def fetch_from_github(repo, store, want_shots):
    """Copy a game's listing and pictures out of a private GitHub repository into a temporary folder."""
    tmp = Path(tempfile.mkdtemp(prefix="studio_site_"))
    def get(rel, to):
        to.parent.mkdir(parents=True, exist_ok=True)
        with open(to, "wb") as f:
            r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw",
                                f"repos/{repo}/contents/{rel}"], stdout=f, stderr=subprocess.PIPE)
        if r.returncode:
            to.unlink(missing_ok=True)
        return r.returncode == 0
    get(f"{store}/aso_store_listings_18_languages.json", tmp / "aso_store_listings_18_languages.json")
    get(f"{store}/graphics/icon_512x512.png", tmp / "graphics" / "icon_512x512.png")
    get(f"{store}/graphics/feature_graphic_1024x500.png", tmp / "graphics" / "feature_graphic_1024x500.png")
    r = subprocess.run(["gh", "api", f"repos/{repo}/contents/{store}/graphics/phone_screenshots",
                        "--jq", '.[] | select(.type=="file") | .name'], capture_output=True, text=True)
    names = sorted(n for n in r.stdout.split() if n.lower().endswith(".png"))[:want_shots]
    for n in names:
        get(f"{store}/graphics/phone_screenshots/{n}", tmp / "graphics" / "phone_screenshots" / n)
    for n in FILM:
        get(f"{store}/video/trang_chu/{n}", tmp / "video" / "trang_chu" / n)
    return tmp


def make_pictures(slug, gfx, tier, shots=4):
    """Shrink the store pictures to WebP. Only existing art is used; nothing new is drawn."""
    from PIL import Image
    out = ROOT / "assets" / "img" / slug
    out.mkdir(parents=True, exist_ok=True)
    made = {"icon": False, "cover": False, "shots": 0}
    icon = gfx / "icon_512x512.png"
    if icon.exists():
        im = Image.open(icon).convert("RGBA")
        side = 256 if tier == "featured" else 160
        im.resize((side, side), Image.LANCZOS).save(out / "icon.webp", quality=88, method=6)
        made["icon"] = True
    if tier != "featured":
        return made
    cover = gfx / "feature_graphic_1024x500.png"
    if cover.exists():
        im = Image.open(cover).convert("RGB")
        im.save(out / "cover.webp", quality=82, method=6)
        im.resize((640, 312), Image.LANCZOS).save(out / "cover-640.webp", quality=80, method=6)
        im.save(out / "cover.jpg", quality=84, optimize=True, progressive=True)
        from PIL import ImageFilter
        im.resize((160, 78), Image.LANCZOS).filter(ImageFilter.GaussianBlur(9)).save(out / "bg.webp", quality=72, method=6)
        made["cover"] = True
    files = sorted((gfx / "phone_screenshots").glob("*.png"))[:shots] if (gfx / "phone_screenshots").is_dir() else []
    if files:                                  # keep the old ones when the source has none (a failed download, say)
        for old in out.glob("shot-*.webp"):
            old.unlink()
    for i, f in enumerate(files, 1):
        im = Image.open(f).convert("RGB")
        w = 540
        im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(out / f"shot-{i}.webp", quality=78, method=6)
        made["shots"] += 1
    return made


FILM = ("doan.mp4", "phim.mp4", "bia.webp")       # silent loop, whole film with sound, waiting picture


def copy_film(slug, src):
    """A game that has all three files in playstore/video/trang_chu shows its film on the site."""
    if all((src / n).exists() for n in FILM):
        out = ROOT / "assets" / "video" / slug
        out.mkdir(parents=True, exist_ok=True)
        for n in FILM:
            shutil.copyfile(src / n, out / n)


def refresh(cfg, only):
    data_dir = SRC / "data"
    data_dir.mkdir(exist_ok=True)
    for g in cfg["games"] + cfg["apps"]:
        if only and g["slug"] not in only:
            continue
        tier = g.get("tier", "app")
        if tier == "hidden":
            continue
        tmp = None
        if g["dir"].startswith("gh:"):
            tmp = fetch_from_github(g["dir"][3:], g["store"], 4)
            store, gfx = tmp, tmp / "graphics"
        else:
            store = WORKSPACE / g["dir"] / Path(g["store"])
            gfx = store / "graphics"
        if not store.is_dir():
            say(f"  [!] {g['slug']}: {store} not found here, keeping what the site already has")
            continue
        texts = listing_texts(store)
        for lang, t in (g.get("title") or {}).items():
            texts.setdefault(lang, {"title": t, "short": "", "full": ""})
        if "en" in texts:
            texts.setdefault("vi", texts["en"])
            write_text(data_dir / f"{g['slug']}.json", json.dumps(texts, ensure_ascii=False, indent=1) + "\n")
        made = make_pictures(g["slug"], gfx, tier)
        copy_film(g["slug"], store / "video" / "trang_chu")
        say(f"  {g['slug']}: text {'+'.join(sorted(texts)) or 'MISSING'}, icon {made['icon']}, "
            f"cover {made['cover']}, screenshots {made['shots']}")
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    make_site_art(cfg)


def make_site_art(cfg):
    """Site icon and the share picture, put together from the games' own covers."""
    from PIL import Image, ImageDraw
    assets = ROOT / "assets"
    for side in (48, 180, 512):
        k = side / 48
        im = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, side - 1, side - 1], radius=round(12 * k), fill="#000000")
        for x, y, col in ((9, 9, "#ffffff"), (26, 9, "#ffffff"), (9, 26, "#ffffff"), (26, 26, "#ffc531")):
            d.rounded_rectangle([round(x * k), round(y * k), round((x + 13) * k), round((y + 13) * k)],
                                radius=round(4 * k), fill=col)
        im.save(assets / f"icon-{side}.png", optimize=True)
    covers = [ROOT / "assets" / "img" / g["slug"] / "cover.jpg" for g in cfg["games"] if g["tier"] == "featured"]
    covers = [c for c in covers if c.exists()][:9]
    if covers:
        sheet = Image.new("RGB", (1200, 630), "#000000")
        cols = 3
        rows = -(-len(covers) // cols)
        cw, ch = 1200 // cols, 630 // rows
        for i, c in enumerate(covers):
            im = Image.open(c).convert("RGB")
            scale = max(cw / im.width, ch / im.height)
            im = im.resize((round(im.width * scale) + 1, round(im.height * scale) + 1), Image.LANCZOS)
            left, top = (im.width - cw) // 2, (im.height - ch) // 2
            sheet.paste(im.crop((left, top, left + cw, top + ch)), ((i % cols) * cw, (i // cols) * ch))
        sheet.save(assets / "share.jpg", quality=84, optimize=True, progressive=True)


def http_code(url, tries=2):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as err:
            return err.code
        except Exception:
            continue
    return 0


def play_check_url(pkg):
    return f"{PLAY}{pkg}&hl=en&gl=US"


def check_links(cfg):
    codes = {}
    for g in cfg["games"] + cfg["apps"]:
        if g.get("tier") == "hidden":
            continue
        urls = [play_check_url(g["pkg"])]
        if g.get("site"):
            urls += [g["site"], g["site"] + "privacy/"]
        if g.get("web"):
            urls.append(g["web"])
        if g.get("playgama"):
            urls.append(g["playgama"])
        for u in urls:
            codes[u] = http_code(u)
            say(f"  {codes[u]}  {u}")
    write_text(SRC / "data" / "links.json", json.dumps(
        {"checked": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "codes": codes},
        ensure_ascii=False, indent=1) + "\n")
    return codes


def guard(cfg, drop=()):
    """Mistakes that make games vanish from the page without any link breaking. Returns what is wrong.

    Both are checked against facts, not against the wording of a commit: the last committed games.json, and whether
    the Play page answers 200.
    """
    wrong = []
    codes = read_json(SRC / "data" / "links.json", {}).get("codes", {})
    early = [g["slug"] for g in cfg["games"] if g.get("vn") == "show" and codes.get(play_check_url(g["pkg"])) != 200]
    if early:
        wrong.append(f'"vn": "show" on {", ".join(early)}, not public on Google Play yet. Visitors in Vietnam would see '
                     'only these games and every other game would look deleted. Remove "vn" from them.')
    old = subprocess.run(["git", "-C", str(ROOT), "show", "HEAD:_src/games.json"], capture_output=True)
    if old.returncode == 0:
        was = json.loads(old.stdout.decode("utf-8"))
        for kind in ("games", "apps"):
            on_page = {g["slug"] for g in cfg[kind] if g.get("tier") != "hidden"}
            lost = [g["slug"] for g in was[kind]
                    if g.get("tier") != "hidden" and g["slug"] not in on_page and g["slug"] not in drop]
            if lost:
                wrong.append(f"{kind} on the site now but missing from games.json: {', '.join(lost)}. Add a game, never "
                             f"replace the list. If the owner asked to take it off the page: --drop {' '.join(lost)}")
    return wrong


def load_games(cfg):
    codes = read_json(SRC / "data" / "links.json", {}).get("codes", {})
    games, apps = [], []
    for g in cfg["games"] + cfg["apps"]:
        tier = g.get("tier", "app")
        if tier == "hidden":
            continue
        texts = read_json(SRC / "data" / f"{g['slug']}.json", None)
        img = ROOT / "assets" / "img" / g["slug"]
        if not texts or not (img / "icon.webp").exists():
            say(f"  [!] {g['slug']}: no text or icon yet (run --refresh), left out")
            continue
        g = dict(g, tier=tier, t=texts, play=PLAY + g["pkg"])
        live = codes.get(play_check_url(g["pkg"])) == 200
        g["stage"] = "public" if live else g.get("stage", "dev")
        g["show_play"] = g["stage"] in ("closed", "public")
        g["playgama_ok"] = bool(g.get("playgama")) and codes.get(g["playgama"]) == 200
        g["site_ok"] = bool(g.get("site")) and codes.get(g["site"]) == 200
        g["web_ok"] = bool(g.get("web")) and codes.get(g["web"]) == 200
        g["policy"] = g["site"] + "privacy/" if g.get("site") and codes.get(g["site"] + "privacy/") == 200 else ""
        g["shots"] = sorted(p.name for p in img.glob("shot-*.webp"))
        g["has_cover"] = (img / "cover.webp").exists()
        g["film"] = all((ROOT / "assets" / "video" / g["slug"] / n).exists() for n in FILM)
        if tier == "app":
            if live:                      # apps are listed only while their Play page is open to everyone
                apps.append(g)
        elif tier == "featured" and not g["has_cover"]:
            say(f"  [!] {g['slug']}: no cover picture, shown as a small tile")
            games.append(dict(g, tier="more"))
        else:
            games.append(g)
    return games, apps


# ------------------------------------------------------------------------------------------------ small helpers
def names(g, lang):
    """'Bus Depot Jam: Color Parking' -> ('Bus Depot Jam', 'Color Parking')."""
    title = g["t"][lang]["title"]
    head, _, tail = title.partition(":")
    return head.strip(), tail.strip()


def num(n, lang):
    s = f"{n:,}"
    return s.replace(",", ".") if lang == "vi" else s


def root(lang):
    return "/vi/" if lang == "vi" else "/"


def img(slug, name):
    return f"/assets/img/{slug}/{name}"


def ext(url):
    """Links that leave this site open in a new tab."""
    return "" if url.startswith(C.ORIGIN) or url.startswith("/") else ' target="_blank" rel="noopener"'


ICON_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5z"/></svg>'
ICON_STORE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 3.6v16.8c0 .5.5.8 1 .5l9-8.9zM15.2 13.2l2.7 2.7-10 5.7zM15.2 10.8 7.9 2.4l10 5.7zM16.5 12l2.9-2.9 2 1.2c.8.4.8 1.5 0 1.9l-2 1.2z"/></svg>'
LOGO = ('<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="5" y="5" width="17" height="17" rx="5" fill="#fff"/>'
        '<rect x="26" y="5" width="17" height="17" rx="5" fill="#fff"/><rect x="5" y="26" width="17" height="17" rx="5" fill="#fff"/>'
        '<rect x="26" y="26" width="17" height="17" rx="5" fill="#ffc531"/></svg>')
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><rect width="48" height="48" rx="12"/>'
           '<rect x="9" y="9" width="13" height="13" rx="4" fill="#fff"/><rect x="26" y="9" width="13" height="13" rx="4" fill="#fff"/>'
           '<rect x="9" y="26" width="13" height="13" rx="4" fill="#fff"/><rect x="26" y="26" width="13" height="13" rx="4" fill="#ffc531"/></svg>')


def status_chip(g, t):
    return f'<li class="chip {g["stage"]}">{e(t["st_" + g["stage"]])}</li>'


ICON_NEXT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>'


def buttons(g, t, *, detail=False):
    out = []
    restricted = "" if in_vn(g) else " vn-restricted"
    if g["web_ok"]:
        out.append(f'<a class="btn play{restricted}" href="{e(g["web"])}"{ext(g["web"])}>{ICON_PLAY}{e(t["play_web"])}</a>')
    if g["show_play"]:
        out.append(f'<a class="btn store{restricted}" href="{e(g["play"])}" target="_blank" rel="noopener">{ICON_STORE}{e(t["play_store"])}</a>')
    if detail and g["site_ok"]:
        out.append(f'<a class="btn line{restricted}" href="{e(g["site"])}">{e(t["g_site"])}</a>')
    if g["playgama_ok"]:
        out.append(f'<a class="btn line vn-restricted" href="{e(g["playgama"])}" target="_blank" rel="noopener">{ICON_PLAY}Playgama</a>')
    if not out and not detail:
        out.append(f'<span class="btn off">{e(t["soon"])}</span>')
    return "".join(out)


# ------------------------------------------------------------------------------------------------ description
BULLET = re.compile(r"^[•★\-–*]\s*")
NBSP = "\u00a0"


def tie(text, at_least=150):
    """Glue the last few words of a long sentence together, so a single word never drops alone onto the last line.
    Short texts are evened out by the browser (text-wrap: balance), which stops working past six lines."""
    words = text.rstrip().split(" ")
    if len(text) < at_least or len(words) < 6:
        return text
    k, n = 1, len(words[-1])
    while k < 5 and n < 20:
        k += 1
        n += len(words[-k]) + 1
    return " ".join(words[:-k]) + " " + NBSP.join(words[-k:])


def tie_html(s):
    """tie() for a string that may hold tags: only the plain words after the last tag are glued."""
    cut = s.rfind(">") + 1
    return s if len(s) < 150 or len(s) - cut < 30 else s[:cut] + tie(s[cut:], 0)


def describe(full):
    """Turn a plain-text store description into headings, paragraphs and lists."""
    out = []
    for block in re.split(r"\n\s*\n", full.strip()):
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        lines = [ln for ln in lines if "http" not in ln and "@" not in ln]   # links and email are in the side box
        if not lines:
            continue
        first = lines[0]
        if len(lines) > 1 and not BULLET.match(first) and len(first) <= 70 and first[-1] not in ".!:":
            lines.pop(0)
            if first.isupper():
                first = first[0] + first[1:].lower()
            out.append(f"<h3>{e(first)}</h3>")
        items = []
        def flush():
            if items:
                out.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
                items.clear()
        for ln in lines:
            if BULLET.match(ln):
                text = BULLET.sub("", ln)
                label, sep, rest = text.partition(": ")
                if sep and len(label) <= 28 and len(label.split()) <= 4:
                    items.append(f"<strong>{e(label)}:</strong> {e(tie(rest))}")
                else:
                    items.append(e(tie(text)))
            else:
                flush()
                out.append(f"<p>{e(tie(ln))}</p>")
        flush()
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------ page shell
def shell(lang, path, title, desc, body, *, css, share=None, current="", jsonld=None, alt=True, bar=True):
    """alt: the same page exists in the other language. bar: show the short notice in the default Vietnam view."""
    t = C.T[lang]
    r = root(lang)
    other = "vi" if lang == "en" else "en"
    other_href = root(other) + (path if alt else "") + ("?view=en" if other == "en" else "")
    url = {lg: C.ORIGIN + root(lg) + path for lg in LANGS}
    share = C.ORIGIN + (share or "/assets/share.jpg")
    here = ' aria-current="page"'
    # Where no game may be shown in Vietnam, the Games entry goes too: left out of Vietnamese pages, removed by the gate on English ones.
    games_cls = ' class="novn"' if VN_NONE and lang == "en" else ""
    nav = "".join(
        f'<a href="{href}"{games_cls if key == "games" else ""}{here if key == current else ""}>{e(t["nav_" + key])}</a>'
        for key, href in (("games", f"{r}#games"), ("about", f"{r}about/"), ("contact", f"{r}contact/"),
                          ("privacy", f"{r}privacy/"))
        if not (key == "games" and VN_NONE and lang == "vi"))
    foot_games = "" if VN_NONE and lang == "vi" else f'<li{games_cls}><a href="{r}#games">{e(t["nav_games"])}</a></li>\n'
    hreflang = "".join(f'<link rel="alternate" hreflang="{lg}" href="{url[lg]}">\n' for lg in LANGS if alt or lg == lang)
    vnbar = ""
    if bar or lang == "en":
        catalogue_bar = " vn-catalogue" if not bar else ""
        vnbar = (f'<p class="vnbar vnonly{catalogue_bar}">{e(t["vn_bar"])} '
                 f'<a href="{r}terms/#vietnam">{e(t["vn_terms"])}</a></p>\n')
    ads = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={C.ADSENSE_CLIENT}" '
           'crossorigin="anonymous"></script>\n') if ADS_LIVE else ""
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>\n' if jsonld else ""
    brand = f'{LOGO}<span>{C.BRAND} <b>{C.BRAND_TAIL}</b></span>'
    return f"""<!doctype html>
<html lang="{lang}"{' class="vn"' if lang == 'vi' else ''}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{VN_GATE if lang == 'en' else ''}<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url[lang]}">
{hreflang}<link rel="alternate" hreflang="x-default" href="{url['en'] if alt or lang == 'en' else url[lang]}">
<meta name="google-adsense-account" content="{C.ADSENSE_CLIENT}">
<meta name="theme-color" content="#000000">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/icon-48.png" sizes="48x48" type="image/png">
<link rel="apple-touch-icon" href="/assets/icon-180.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{C.BRAND} {C.BRAND_TAIL}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url[lang]}">
<meta property="og:image" content="{share}">
<meta property="og:locale" content="{'vi_VN' if lang == 'vi' else 'en_US'}">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="/assets/fonts/bvp-800.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/{css}">
<script defer src="/dem.js"></script>
{ads}{ld}</head>
<body>
<a class="skip" href="#main">{e(t['skip'])}</a>
<header class="top"><div class="wrap bar">
<a class="brand" href="{r}">{brand}</a>
<nav class="nav" aria-label="{e(t['foot_site'])}">{nav}</nav>
<a class="lang" href="{other_href}" lang="{other}" hreflang="{other}">{e(t['other_lang'])}</a>
</div></header>
{vnbar}<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="foot-in">
<div><a class="brand" href="{r}">{brand}</a><p>{e(t['foot_about'])}</p></div>
<div><h2>{e(t['foot_site'])}</h2><ul>
{foot_games}<li><a href="{r}about/">{e(t['nav_about'])}</a></li>
<li><a href="{r}contact/">{e(t['nav_contact'])}</a></li>
<li><a href="{r}privacy/">{e(t['nav_privacy'])}</a></li>
<li><a href="{r}terms/">{e(t['nav_terms'])}</a></li>
</ul></div>
<div><h2>{e(t['foot_contact'])}</h2><ul>
<li><a href="mailto:{C.EMAIL}">{C.EMAIL}</a></li>
<li><a href="{C.PLAY_DEV}" target="_blank" rel="noopener">Google Play</a></li>
<li><a href="{C.YOUTUBE}" target="_blank" rel="noopener">YouTube</a></li>
</ul></div>
</div>
<p class="legal">{e(t['foot_legal'])}</p>
</div></footer>
</body>
</html>
"""


# ------------------------------------------------------------------------------------------------ pages
def chips_of(g, t, lang, free=False):
    out = status_chip(g, t)
    if g.get("levels"):
        out += f'<li class="chip">{num(g["levels"], lang)} {e(t["levels"])}</li>'
    if free:
        out += f'<li class="chip">{e(t["free"])}</li>'
    return out


def film(g, t, lang, cls):
    """The game's film: a silent loop that runs while it is on screen, and a button for the whole film with sound.
    Everything is served from this site. Without scripts the button opens the film file."""
    name = names(g, lang)[0]
    at = f"/assets/video/{g['slug']}/"
    return (f'<div class="{cls} film"><video muted loop playsinline preload="none" poster="{at}bia.webp" data-src="{at}doan.mp4" '
            f'width="1280" height="720" aria-label="{e(t["film_alt"].format(name=name))}"></video>'
            f'<a class="film-go" href="{at}phim.mp4">{ICON_PLAY}<span>{e(t["film"])}</span></a></div>')


def show(g, t, lang):
    """One screen of the home page: the game's art on the right, its name, one sentence and its links on the left."""
    name, sub = names(g, lang)
    slug = g["slug"]
    href = f'{root(lang)}games/{slug}/'
    phone = ""
    art = (f'<a class="show-cover" href="{href}" tabindex="-1" aria-hidden="true"><img src="{img(slug, 'cover-640.webp')}" '
           f'srcset="{img(slug, 'cover-640.webp')} 640w, {img(slug, 'cover.webp')} 1024w" sizes="(min-width:900px) 600px, 92vw" '
           f'width="1024" height="500" alt="" loading="lazy" decoding="async"></a>')
    if g["film"]:
        art = film(g, t, lang, "show-cover")
    elif g["shots"]:
        phone = (f'<img class="show-phone" src="{img(slug, g["shots"][0])}" width="540" height="960" '
                 f'alt="{e(t["shot_alt"].format(name=name, n=1))}" loading="lazy" decoding="async">')
    return f"""<section class="show{nv(g, lang)}" id="{slug}" aria-labelledby="t-{slug}">
<img class="show-bg" src="{img(slug, 'bg.webp')}" width="160" height="78" alt="" aria-hidden="true" loading="lazy" decoding="async">
<div class="wrap show-in">
<div>
<img class="show-icon" src="{img(slug, 'icon.webp')}" width="88" height="88" alt="{e(t['icon_alt'].format(name=name))}" loading="lazy" decoding="async">
<h2 id="t-{slug}"><a href="{href}">{e(name)}</a></h2>
{f'<p class="kind">{e(sub)}</p>' if sub else ''}
<p class="tag">{e(g['t'][lang]['short'])}</p>
<ul class="chips">{chips_of(g, t, lang)}</ul>
<div class="btns">{buttons(g, t)}</div>
<a class="arrow" href="{href}">{e(t['details'])}{ICON_NEXT}</a>
</div>
<div class="show-art{' has-film' if g['film'] else ''}">{art}{phone}</div>
</div>
</section>"""


def tile(g, t, lang, link_page=False):
    name, sub = names(g, lang)
    links = []
    if link_page:
        links.append(f'<a href="{root(lang)}games/{g["slug"]}/">{e(t["details"])}</a>')
    else:
        restriction = '' if in_vn(g) else ' class="vn-restricted"'
        if g["web_ok"]:
            links.append(f'<a{restriction} href="{e(g["web"])}"{ext(g["web"])}>{e(t["play_web"])}</a>')
        if g["show_play"]:
            links.append(f'<a{restriction} href="{e(g["play"])}" target="_blank" rel="noopener">{e(t["play_store"])}</a>')
        if g["site_ok"]:
            links.append(f'<a{restriction} href="{e(g["site"])}">{e(t["g_site"])}</a>')
    return f"""<li class="tile{nv(g, lang)}"><img src="{img(g['slug'], 'icon.webp')}" width="68" height="68" alt="{e(t['icon_alt'].format(name=name))}" loading="lazy" decoding="async">
<div><h3>{e(name)}</h3><p>{e(g['t'][lang]['short'])}</p><p class="links">{''.join(links)}</p></div></li>"""


def home(lang, games, apps, css):
    t = C.T[lang]
    r = root(lang)
    # Vietnamese pages are built without the games that may not be shown in Vietnam; English pages mark them for the gate.
    shown = [g for g in games if lang == "en" or in_vn(g)]
    apps = [a for a in apps if lang == "en" or in_vn(a)]
    feat = [g for g in shown if g["tier"] == "featured"]
    playable = sum(g["stage"] != "dev" for g in feat)      # a game still being made is shown but not counted
    more = [g for g in shown if g["tier"] == "more"]
    levels = sum(g.get("levels", 0) for g in feat) // 1000 * 1000

    # Every game at a glance; a tap runs down to that game's own screen. The last two words of a long name stay together.
    def short(g):
        words = names(g, lang)[0].split(" ")
        return " ".join(words[:-2] + [NBSP.join(words[-2:])]) if len(words) > 2 else " ".join(words)
    wall = "".join(f'<li class="{nv(g, lang).strip()}"><a href="#{g["slug"]}"><img src="{img(g["slug"], "icon.webp")}" width="256" height="256" alt="" decoding="async">'
                   f'<b>{e(short(g))}</b></a></li>' for g in feat)
    why = "".join(f'<li><span class="n">{i:02d}</span><h3>{e(h)}</h3><p>{e(p)}</p></li>'
                  for i, (h, p) in enumerate(t["why"], 1))
    more_html = ""
    if more:
        more_html = f"""<section class="sec tight"><div class="wrap">
<div class="sec-head"><h2>{e(t['more_h2'])}</h2><p>{e(t['more_p'])}</p></div>
<ul class="tiles">{''.join(tile(g, t, lang) for g in more)}</ul>
</div></section>"""
    apps_html = ""
    if apps:
        items = "".join(
            f'<li class="{nv(a, lang).strip()}"><a href="{e(a["play"])}" target="_blank" rel="noopener"><img src="{img(a["slug"], "icon.webp")}" width="60" height="60" alt="" loading="lazy" decoding="async">'
            f'<b>{e(names(a, lang)[0])}</b><small>{e(names(a, lang)[1])}</small></a></li>' for a in apps)
        apps_html = f"""<section class="sec tight"><div class="wrap">
<div class="sec-head"><h2>{e(t['apps_h2'])}</h2><p>{e(t['apps_p'])}</p></div>
<ul class="apps">{items}<li><a class="all" href="{C.PLAY_DEV}" target="_blank" rel="noopener">{ICON_NEXT}<b>{e(t['apps_all'])}</b></a></li></ul>
</div></section>"""
    # The Vietnamese page omits the test games. The English page shows them in Vietnam after the language choice.
    games_block = f"""<section class="hero" id="games"><div class="wrap">
<h1>{e(t['hero_h1'])}</h1>
<p class="h1b">{e(t['hero_sub'].format(n=playable))}</p>
<ul class="wall">{wall}</ul>
<p class="lead">{e(t['hero_p'])}</p>
</div>
</section>
<div>
{chr(10).join(show(g, t, lang) for g in feat)}
</div>
<div class="wrap"><p class="note{' vn-restricted' if VN_NONE else ''}">{t['note']}</p></div>
<section class="sec"><div class="wrap about">
<div><h2>{e(t['about_h2'])}</h2><p>{e(t['about_p'])}</p><a class="arrow" href="{r}about/">{e(t['learn'])}{ICON_NEXT}</a></div>
<ul class="nums"><li><b>{playable}</b><span>{e(t['stat_games'])}</span></li><li><b>{num(levels, lang)}+</b><span>{e(t['stat_levels'])}</span></li><li><b>{e(t['stat_langs_n'])}</b><span>{e(t['stat_langs'])}</span></li><li><b>{e(t['stat_off_n'])}</b><span>{e(t['stat_offline'])}</span></li></ul>
</div></section>
<section class="sec tight"><div class="wrap">
<div class="sec-head"><h2>{e(t['why_h2'])}</h2><p>{e(t['why_p'])}</p></div>
<ul class="why">{why}</ul>
</div></section>
{more_html}"""
    notice = ""
    if VN_NONE:
        notice = vn_hero(lang)
        games_block = "" if lang == "vi" else f'<div class="novn">\n{games_block}\n</div>'
    body = f"""{notice}
{games_block}
{apps_html}
<section class="sec hello"><div class="wrap">
<h2>{e(t['hello_h2'])}</h2>
<p>{e(t['hello_p'])}</p>
<a class="btn play" href="{r}contact/">{e(t['hello_btn'])}</a>
</div></section>"""
    ld = {"@context": "https://schema.org", "@type": "Organization", "name": f"{C.BRAND} {C.BRAND_TAIL}",
          "url": C.ORIGIN + "/", "logo": C.ORIGIN + "/assets/icon-512.png", "email": C.EMAIL,
          "sameAs": [C.PLAY_DEV, C.YOUTUBE]}
    bare = VN_NONE and lang == "vi"        # the Vietnamese home page has no game on it: it is not titled as a games page
    return shell(lang, "", t["vn_title"] if bare else t["home_title"], t["vn_desc"] if bare else t["home_desc"], body,
                 css=css, current="" if bare else "games", jsonld=ld, bar=not VN_NONE)


def game_page(lang, g, games, css):
    t = C.T[lang]
    r = root(lang)
    name, sub = names(g, lang)
    txt = g["t"][lang]
    chips = chips_of(g, t, lang)
    shots = ""
    if g["shots"]:
        lis = "".join(
            f'<li><img src="{img(g["slug"], s)}" width="540" height="960" alt="{e(t["shot_alt"].format(name=name, n=i))}" loading="lazy" decoding="async"></li>'
            for i, s in enumerate(g["shots"], 1))
        shots = f'<section class="sec tight"><div class="wrap"><div class="sec-head"><h2>{e(t["g_shots"])}</h2></div><ul class="shots">{lis}</ul></div></section>'
    facts = [(t["g_platform"], t["g_android_web"] if g["web_ok"] else t["g_android"]), (t["g_price"], t["free"])]
    if g.get("levels"):
        facts.append((t["g_levels"], num(g["levels"], lang)))
    facts += [(t["g_status"], t["st_" + g["stage"]]), (t["g_maker"], C.BRAND)]
    hidden = not in_vn(g)
    side_heading = f"<h2>{e(t['g_where'])}</h2>"
    if hidden:
        side_heading = (f'<h2 class="vn-restricted">{e(t["g_where"])}</h2>'
                        f'<h2 class="vnonly vn-catalogue">{e(t["g_facts"])}</h2>')
    fine = []
    if g["stage"] == "closed":
        fine.append(e(t["g_closed_note"]))
    elif g["stage"] == "dev":
        fine.append(e(t["g_dev_note"]))
    if g["policy"]:
        fine.append(f'<a href="{e(g["policy"])}">{e(t["g_policy"])}</a>')
    others = [x for x in games if x["tier"] == "featured" and x["slug"] != g["slug"]
              and (lang == "en" or in_vn(x))]
    at = [x["slug"] for x in games if x["tier"] == "featured"].index(g["slug"])
    others = (others[at:] + others[:at])[:3]
    art = (f'<div class="g-art"><img src="{img(g["slug"], "cover.webp")}" width="1024" height="500" '
           f'alt="{e(t["art_alt"].format(name=name))}" fetchpriority="high"></div>')
    if g["film"]:
        art = film(g, t, lang, "g-art")
    body = f"""<div class="g-top">
<img class="show-bg" src="{img(g['slug'], 'bg.webp')}" width="160" height="78" alt="" aria-hidden="true">
<div class="wrap">
<p class="crumbs"><a href="{r}">{e(t['crumb_home'])}</a><span>›</span><a href="{r}#games">{e(t['nav_games'])}</a><span>›</span>{e(name)}</p>
<section class="g-hero">
{art}
<div>
<div class="g-id"><img src="{img(g['slug'], 'icon.webp')}" width="88" height="88" alt="{e(t['icon_alt'].format(name=name))}">
<div><h1>{e(name)}</h1>{f'<p class="kind">{e(sub)}</p>' if sub else ''}</div></div>
<p class="tag">{e(txt['short'])}</p>
<ul class="chips">{chips}</ul>
<div class="btns">{buttons(g, t)}</div>
</div>
</section>
</div>
</div>
{shots}
<section class="sec tight"><div class="wrap cols">
<div class="prose"><h2>{e(t['g_about'])}</h2>
{describe(txt['full'])}
</div>
<aside class="side">{side_heading}
<dl class="facts">{''.join(f'<dt>{e(k)}</dt><dd>{e(v)}</dd>' for k, v in facts)}</dl>
{buttons(g, t, detail=True)}
{''.join(f'<p class="fine">{f}</p>' for f in fine)}
</aside>
</div></section>
<section class="sec tight"><div class="wrap">
<div class="sec-head"><h2>{e(t['g_more'])}</h2></div>
<ul class="tiles">{''.join(tile(x, t, lang, link_page=True) for x in others)}</ul>
</div></section>"""
    ld = {"@context": "https://schema.org", "@type": "VideoGame", "name": name, "description": txt["short"],
          "image": C.ORIGIN + img(g["slug"], "cover.jpg"), "url": C.ORIGIN + r + f"games/{g['slug']}/",
          "applicationCategory": "Game", "genre": "Puzzle",
          "operatingSystem": "Android" + (", Web browser" if g["web_ok"] else ""),
          "gamePlatform": ["Android"] + (["Web browser"] if g["web_ok"] else []),
          "inLanguage": lang, "publisher": {"@type": "Organization", "name": C.BRAND},
          "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}
    title = f"{txt['title']} | {C.BRAND} {C.BRAND_TAIL}"
    path = f"games/{g['slug']}/"
    restriction = nv(g, lang).strip()
    if restriction:
        notice = vn_hero(lang, path, catalogue=restriction == "novn")
        body = f'{notice}\n<div class="{restriction}">\n{body}\n</div>'
    return shell(lang, path, title, txt["short"], body, css=css,
                 share=img(g["slug"], "cover.jpg"), jsonld=ld, alt=not hidden, bar=not hidden)


def text_page(lang, key, css):
    t = C.T[lang]
    title, desc, lede, blocks = C.PAGES[key][lang]
    fill = {"email": C.EMAIL, "phone": C.PHONE_SHOWN, "youtube": C.YOUTUBE, "playdev": C.PLAY_DEV,
            "updated": C.UPDATED[lang], "root": root(lang)}
    out = []
    for b in blocks:
        kind = b[0]
        if kind == "h2":            # ("h2", text) or ("h2", text, id) for a heading other pages link to
            out.append(f'<h2 id="{b[2]}">{e(b[1])}</h2>' if len(b) > 2 else f"<h2>{e(b[1])}</h2>")
        elif kind == "p":
            out.append(f"<p>{tie_html(b[1].format(**fill))}</p>")
        elif kind == "p_noads":
            if not ADS_LIVE:
                out.append(f"<p>{tie_html(b[1].format(**fill))}</p>")
        elif kind == "ul":
            out.append("<ul>" + "".join(f"<li>{tie_html(i.format(**fill))}</li>" for i in b[1]) + "</ul>")
        elif kind == "contact":
            a, p, y = C.CONTACT_LABELS[lang]
            out.append(f"""</div><ul class="contact">
<li><span>{e(a)}</span><a href="mailto:{C.EMAIL}">{C.EMAIL}</a></li>
<li><span>{e(p)}</span><a href="tel:{C.PHONE}">{C.PHONE_SHOWN}</a></li>
<li><span>{e(y)}</span><a href="{C.YOUTUBE}" target="_blank" rel="noopener">@StudioAppVN</a></li>
</ul><div class="prose">""")
    body = f"""<div class="wrap page">
<h1>{e(title)}</h1>
<p class="lede">{e(lede.format(**fill))}</p>
<div class="prose">
{chr(10).join(out)}
</div>
</div>""".replace('<div class="prose">\n</div>', "")
    return shell(lang, f"{key}/", f"{title} | {C.BRAND} {C.BRAND_TAIL}", desc, body, css=css, current=key)


def not_found(css):
    t, v = C.T["en"], C.T["vi"]
    body = f"""<div class="wrap page">
<h1>{e(t['nf_title'])}</h1>
<p class="lede">{e(t['nf_p'])}</p>
<p><a class="btn play" href="/">{e(t['nf_btn'])}</a></p>
<p class="lede" lang="vi">{e(v['nf_p'])} <a href="/vi/">{e(v['nf_btn'])}</a></p>
</div>"""
    page = shell("en", "", t["nf_title"], t["nf_p"], body, css=css)
    return page.replace('<meta name="description"', '<meta name="robots" content="noindex">\n<meta name="description"', 1)


def render(cfg):
    global VN_NONE
    games, apps = load_games(cfg)
    VN_NONE = not any(in_vn(g) for g in games)
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    style = (SRC / "style.css").read_text(encoding="utf-8")
    css = f"site.{hashlib.sha256(style.encode()).hexdigest()[:8]}.css"
    for old in assets.glob("site.*.css"):
        old.unlink()
    write_text(assets / css, style)
    write_text(assets / "favicon.svg", FAVICON)
    for d in GENERATED_DIRS:
        shutil.rmtree(ROOT / d, ignore_errors=True)
    pages = {}
    for lang in LANGS:
        base = "vi/" if lang == "vi" else ""
        pages[base + "index.html"] = home(lang, games, apps, css)
        for g in games:
            if g["tier"] == "featured" and (lang == "en" or in_vn(g)):
                pages[f"{base}games/{g['slug']}/index.html"] = game_page(lang, g, games, css)
        for key in C.PAGES:
            pages[f"{base}{key}/index.html"] = text_page(lang, key, css)
    today = datetime.date.today().isoformat()
    urls = [C.ORIGIN + "/" + p[:-len("index.html")] for p in pages]
    pages["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            + "".join(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    pages["robots.txt"] = f"User-agent: *\nAllow: /\nDisallow: /_src/\n\nSitemap: {C.ORIGIN}/sitemap.xml\n"
    pages["404.html"] = not_found(css)
    code = (SRC / "film.js").read_text(encoding="utf-8")
    js = f"film.{hashlib.sha256(code.encode()).hexdigest()[:8]}.js"
    for old in assets.glob("film.*.js"):
        old.unlink()
    write_text(assets / js, code)
    for rel, text in pages.items():
        if 'class="film-go"' in text:
            pages[rel] = text = text.replace("</body>", f'<script src="/assets/{js}" defer></script>\n</body>')
        write_text(ROOT / rel, text)
    feat = [g["slug"] for g in games if g["tier"] == "featured"]
    more = [g["slug"] for g in games if g["tier"] == "more"]
    say(f"built {len(pages)} files | cards: {', '.join(feat)} | tiles: {', '.join(more)} | apps: {len(apps)}"
        f" | AdSense script: {'ON' if ADS_LIVE else 'off (meta tag and ads.txt only)'}")
    for g in games:
        gaps = [k for k, ok in (("web", g["web_ok"]), ("Google Play", g["show_play"]), ("game page", g["site_ok"])) if not ok]
        if gaps:
            say(f"  no link yet: {g['slug']}: {', '.join(gaps)}")
    return pages, games, apps


# ------------------------------------------------------------------------------------------------ checks
HREF = re.compile(r'(?:href|src)="([^"]+)"')
SRCSET = re.compile(r'srcset="([^"]+)"')


def built_files():
    skip = {".git", "_src"}
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & skip):
            yield p


def check_built(games):
    """Every internal link and picture must exist; every outside link is fetched once."""
    inside, outside = set(), {}
    for p in built_files():
        if p.suffix != ".html":
            continue
        text = p.read_text(encoding="utf-8")
        refs = HREF.findall(text) + [u.split()[0] for s in SRCSET.findall(text) for u in s.split(",")]
        for ref in refs:
            ref = html.unescape(ref)
            if ref.startswith(("mailto:", "tel:", "#", "data:")):
                continue
            if ref.startswith(C.ORIGIN):
                tail = ref[len(C.ORIGIN):]
                if tail.split("/")[1:2] and (ROOT / tail.split("/")[1]).exists() or tail in ("", "/"):
                    ref = tail or "/"
            if ref.startswith("/"):
                inside.add((urllib.parse.urlsplit(ref).path, p.relative_to(ROOT).as_posix()))
            elif ref.startswith("http"):
                outside.setdefault(ref, p.relative_to(ROOT).as_posix())
    bad = 0
    for ref, where in sorted(inside):
        target = ROOT / ref.lstrip("/")
        if ref.endswith("/"):
            target = target / "index.html"
        if not target.exists():
            bad += 1
            say(f"  MISSING {ref}  (in {where})")
    say(f"inside the site: {len(inside)} links and pictures, {bad} missing")
    waiting = {g["play"] for g in games if g["stage"] == "closed"}
    for ref, where in sorted(outside.items()):
        if "googlesyndication" in ref or "schema.org" in ref:
            continue
        code = http_code(ref)
        if code == 200:
            mark = "ok  "
        elif ref in waiting and code == 404:
            mark = "wait"       # closed testing: opens when the game goes public
        elif code in (403, 429):
            mark = "shut"       # the site turns scripts away; open it in a browser to be sure
        else:
            mark = "FAIL"
            bad += 1
        say(f"  {mark} {code}  {ref}")
    return bad


def verify_live(pages):
    bad = 0
    stamp = int(datetime.datetime.now().timestamp())
    def same(rel):
        nonlocal bad
        url = C.ORIGIN + "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)
        try:
            # a fresh query string gets past the ten-minute cache in front of GitHub Pages
            req = urllib.request.Request(f"{url}?t={stamp}", headers={"User-Agent": UA, "Cache-Control": "no-cache"})
            live = urllib.request.urlopen(req, timeout=30).read()
            ok = live.replace(b"\r\n", b"\n") == (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
        except Exception as err:
            ok, live = False, str(err).encode()
        bad += not ok
        say(f"  {'same' if ok else 'DIFFERENT'}  {url}")
    for rel in sorted(pages):
        if rel != "404.html":
            same(rel)
    for rel in ("ads.txt", "app-ads.txt", "dem.js", ".well-known/assetlinks.json"):
        same(rel)
    say(f"live site: {bad} files differ from this folder" if bad else "live site matches this folder")
    return bad


def main():
    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", nargs="*", metavar="SLUG", help="re-read listings and pictures (all games, or the ones named)")
    ap.add_argument("--check", action="store_true", help="ask which Google Play pages, game pages and web versions are live")
    ap.add_argument("--links", action="store_true", help="check every link and picture of the built pages")
    ap.add_argument("--verify", action="store_true", help="compare the live site with this folder")
    ap.add_argument("--drop", nargs="+", default=[], metavar="SLUG", help="games the owner asked to take off the page")
    a = ap.parse_args()
    cfg = load_config()
    if a.refresh is not None:
        say("reading listings and pictures")
        refresh(cfg, set(a.refresh))
    if a.check:
        say("checking which links are live")
        check_links(cfg)
    wrong = guard(cfg, a.drop)
    if wrong:
        for w in wrong:
            say(f"  [STOP] {w}")
        sys.exit(2)
    pages, games, _ = render(cfg)
    bad = 0
    if a.links:
        bad += check_built(games)
    if a.verify:
        bad += verify_live(pages)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

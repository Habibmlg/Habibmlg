#!/usr/bin/env python3
"""Turn a JSON spec into finished, exact-size graphics (PNG, plus PDF for carousels).

    python render_design.py spec.json --out out_folder [--pdf] [--sheet] [--urdu-font FONT.ttf]

The spec format is described in references/design.md. Text shrinks to fit by itself. If it has to
shrink too far, the script says so, and the fix is fewer words, not smaller type.
"""
import argparse
import base64
import glob
import html
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = HERE.parent / "assets" / "fonts"

# name: (width, height, (safe top, right, bottom, left))
FORMATS = {
    "ig-portrait": (1080, 1350, (84, 84, 84, 84)),
    "ig-tall": (1080, 1440, (96, 84, 96, 84)),
    "square": (1080, 1080, (76, 76, 76, 76)),
    # Vertical video: apps cover the top, the bottom and the right edge with buttons and captions.
    "vertical": (1080, 1920, (250, 150, 430, 84)),
    "yt-thumb": (1280, 720, (56, 56, 56, 56)),
    "pin": (1000, 1500, (90, 80, 110, 80)),
    "li-carousel": (1080, 1350, (84, 84, 84, 84)),
    "link": (1200, 630, (56, 60, 56, 60)),
    # Banners: only the middle survives on phones, so the side margins are large on purpose.
    "yt-banner": (2560, 1440, (520, 520, 520, 520)),
    "li-banner": (1584, 396, (56, 80, 56, 420)),
    "fb-cover": (1640, 624, (80, 240, 80, 240)),
}

# The painted shop front palette. bg, text, marker background, marker text, quiet line
THEMES = {
    "cobalt": ("#2142D8", "#F7F8FC", "#FFC52E", "#15172E", "#8FA0F2"),
    "mango": ("#FFC52E", "#15172E", "#2142D8", "#F7F8FC", "#B98600"),
    "chalk": ("#F4F6FB", "#15172E", "#FFC52E", "#15172E", "#A9B0C9"),
    "ink": ("#15172E", "#F7F8FC", "#FFC52E", "#15172E", "#5C618C"),
}
ROTATION = ["cobalt", "chalk", "mango", "chalk"]
MAX_WORDS = 45
MIN_COMFORT = 0.74  # below this, body text is under about 12px on a phone


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def data_uri(path, base):
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = Path(base) / p
    if not p.exists():
        sys.exit(f"Image not found: {p}")
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64,{b64(p)}"


def find_urdu_font(given=None):
    """Prefer the font the creator chose, then an installed Jameel Noori, then the bundled Noto."""
    if given:
        if not Path(given).expanduser().exists():
            sys.exit(f"Urdu font not found: {given}")
        return str(Path(given).expanduser())
    home = Path.home() / ".claude"
    hits = glob.glob(str(home / "**" / "Jameel-Noori-Nastaleeq.ttf"), recursive=True)
    return hits[0] if hits else None


def font_css(lang, urdu_font):
    def face(name, file, weight, fmt="woff2", extra=""):
        return (f"@font-face{{font-family:'{name}';src:url(data:font/{fmt};base64,{b64(file)});"
                f"font-weight:{weight};{extra}}}")
    css = [
        face("Anek", FONTS / "anek-latin.woff2", "100 800", extra="font-stretch:75% 125%;"),
        face("Anek", FONTS / "anek-latin-ext.woff2", "100 800",
             extra="font-stretch:75% 125%;unicode-range:U+100-2AF,U+20A0-20C0;"),
    ]
    if lang == "hi":
        css.append(face("AnekD", FONTS / "anek-devanagari.woff2", "100 800"))
    if lang == "ur":
        if urdu_font:
            kind = "ttf" if urdu_font.lower().endswith("ttf") else "otf"
            css.append(face("Nastaliq", urdu_font, "100 900", kind))
        else:
            css.append(face("Nastaliq", FONTS / "nastaliq-400.woff2", "100 500"))
            css.append(face("Nastaliq", FONTS / "nastaliq-700.woff2", "600 900"))
    return "\n".join(css)


def mark_words(safe):
    """*word* becomes a painted marker. Short ones never break across two lines."""
    return re.sub(r"\*(.+?)\*", lambda m: f'<mark{" class=k" if len(m[1]) <= 16 else ""}>{m[1]}</mark>', safe)


def rich(text):
    """Escape, turn *words* into painted markers, and split on newlines into lines that can animate."""
    out = []
    for line in str(text).split("\n"):
        safe = html.escape(line)
        out.append(f'<span class="ln">{mark_words(safe)}</span>')
    return "".join(out)


def block(cls, text, tag="div"):
    return f'<{tag} class="{cls}">{rich(text)}</{tag}>' if text not in (None, "") else ""


def awning(width, height, week, total, theme):
    """The shop awning. With a week number, stripes fill up as the opening gets closer."""
    bg, fg, mark, mark_fg, quiet = theme
    n = total if week is not None else (12 if width <= 1300 else 20)
    w = width / n
    r = w / 2
    body = height - r
    a, b = ("#F7F8FC", "#E4452B")
    parts = []
    for i in range(n):
        x = i * w
        shape = (f"M{x:.2f} 0H{x + w:.2f}V{body:.2f}A{r:.2f} {r:.2f} 0 0 1 {x:.2f} {body:.2f}Z")
        done = week is None or i < week
        fill = (b if i % 2 == 0 else a) if done else "none"
        stroke = "" if done else f' stroke="{fg}" stroke-opacity=".38" stroke-width="3" stroke-dasharray="9 9"'
        parts.append(f'<path d="{shape}" fill="{fill}"{stroke}/>')
        if done and i % 2 == 1:
            parts.append(f'<path d="{shape}" fill="none" stroke="#15172E" stroke-opacity=".10" stroke-width="2"/>')
    return (f'<svg class="awning" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            + "".join(parts) + "</svg>")


def body_html(s):
    layout = s.get("layout", "point")
    if layout == "cover":
        return block("title xl", s.get("title"), "h1") + block("sub", s.get("sub"))
    if layout == "point":
        num = f'<div class="num"><span class="ln">{html.escape(str(s["n"]))}</span></div>' if s.get("n") else ""
        return num + block("title", s.get("title"), "h2") + block("text", s.get("text"))
    if layout == "list":
        items = "".join(f'<li class="ln">{rich_inline(i)}</li>' for i in s.get("items", []))
        kind = "ol" if s.get("numbered") else "ul"
        return block("title", s.get("title"), "h2") + f"<{kind}>{items}</{kind}>" + block("note", s.get("text"))
    if layout == "number":
        return (block("kicker", s.get("title")) + block("big", s.get("number")) + block("text", s.get("text")))
    if layout == "compare":
        def col(c, cls):
            items = "".join(f'<li class="ln">{rich_inline(i)}</li>' for i in c.get("items", []))
            return f'<div class="col {cls}"><h3><span class="ln">{rich_inline(c.get("title", ""))}</span></h3><ul>{items}</ul></div>'
        return (block("title", s.get("title"), "h2") + '<div class="cols">'
                + col(s.get("left", {}), "a") + col(s.get("right", {}), "b") + "</div>")
    if layout == "quote":
        return block("title quote", s.get("title"), "h2") + block("sub", s.get("sub"))
    if layout == "cta":
        return block("title xl", s.get("title"), "h1") + block("text", s.get("text"))
    if layout == "caption":
        return f'<div class="cap">{rich(s.get("title", ""))}</div>'
    sys.exit(f"Unknown layout: {layout}. Use cover, point, list, number, compare, quote, cta or caption.")


def rich_inline(text):
    return mark_words(html.escape(str(text)))


def slide_html(spec, s, i, total, base, urdu_font):
    fmt = s.get("format", spec.get("format", "ig-portrait"))
    if fmt not in FORMATS:
        sys.exit(f"Unknown format: {fmt}. Use one of: {', '.join(FORMATS)}")
    w, h, (pt, pr, pb, pl) = FORMATS[fmt]
    lang = s.get("lang", spec.get("lang", "en"))
    layout = s.get("layout", "point")
    name = s.get("theme") or spec.get("theme") or ("mango" if layout == "cta" else ROTATION[i % len(ROTATION)] if total > 1 else "cobalt")
    if name not in THEMES:
        sys.exit(f"Unknown theme: {name}. Use one of: {', '.join(THEMES)}")
    theme = THEMES[name]
    bg, fg, mark, mark_fg, quiet = theme
    clear = layout == "caption"
    landscape = w > h
    unit = {"yt-banner": 1.15, "li-banner": .8, "fb-cover": .95}.get(fmt) or (
        h / 760 if landscape else min(w, h) / 1080)
    carousel = fmt in ("ig-portrait", "ig-tall", "square", "li-carousel")

    has_awning = s.get("awning", layout in ("cover", "cta")) and not clear and "banner" not in fmt
    aw_h = 0
    if has_awning:
        aw_h = {"vertical": 190}.get(fmt, round(h * (0.13 if landscape else 0.105)))
        pt = max(pt, aw_h + round(46 * unit))

    photo, photo_css = "", ""
    if s.get("image"):
        uri = data_uri(s["image"], base)
        pos = s.get("image_focus", "center")
        if s.get("image_side") and landscape:
            pr = round(w * 0.44)
            photo = f'<div class="photo side" style="background-image:url({uri});background-position:{pos}"></div>'
        else:
            photo = (f'<div class="photo full" style="background-image:url({uri});background-position:{pos}"></div>'
                     '<div class="shade"></div>')
            fg, quiet = "#F7F8FC", "#F7F8FC"
            mark, mark_fg = "#FFC52E", "#15172E"

    awn = awning(w, aw_h, spec.get("week"), spec.get("weeks_total", 12),
                 (bg, fg, mark, mark_fg, quiet)) if has_awning else ""

    tag = s.get("tag", spec.get("tag"))
    head = ""
    if tag and not clear:
        no = f'<b>{html.escape(str(tag["no"]))}</b>' if tag.get("no") else ""
        head = f'<div class="tag"><span>{html.escape(tag.get("series", ""))}</span>{no}</div>'
    page = f'<div class="page">{i + 1}/{total}</div>' if total > 1 and carousel and not clear else ""
    handle = s.get("handle", spec.get("handle", ""))
    swipe = ('<svg class="arrow" viewBox="0 0 60 28"><path d="M2 14H56M44 3L56 14L44 25" fill="none" '
             'stroke="currentColor" stroke-width="5"/></svg>'
             if total > 1 and i < total - 1 and carousel else "")
    foot = "" if clear or fmt == "yt-thumb" else f'<div class="foot"><span>{html.escape(handle)}</span>{swipe}</div>'
    header = "" if clear else f'<div class="head">{head}{page}</div>'

    rtl = lang == "ur"
    fam = {"en": "'Anek'", "hi": "'Anek','AnekD'", "ur": "'Nastaliq','Anek'"}.get(lang, "'Anek'")
    # Nastaliq stacks diagonally, so it needs smaller type and much more line height than Latin.
    lh_title, lh_text, k_lang = {"ur": (1.8, 1.95, .86), "hi": (1.22, 1.42, .92)}.get(lang, (1.04, 1.28, 1.0))
    title_w = {"en": 800, "hi": 800, "ur": 700}.get(lang, 800)
    stretch = "88%" if lang == "en" else "100%"
    big = 1.0 if not landscape else (1.0 if fmt == "yt-thumb" else .82)

    kmax = 1.3 if fmt == "yt-thumb" else 1 if clear or landscape else ((1 if fmt == "vertical" else 1.12) if layout in ("cover", "cta") else 1.42)

    css = f"""
{font_css(lang, urdu_font)}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{'transparent' if clear else bg}}}
body{{font-family:{fam},system-ui,sans-serif;color:{fg};--k:1;--u:{unit * k_lang * big:.4f}px;font-stretch:100%}}
.photo{{position:absolute;background-size:cover}}
.photo.full{{inset:0}} .photo.side{{top:0;bottom:0;right:0;width:42%}}
.shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(21,23,46,.55),rgba(21,23,46,.28) 38%,rgba(21,23,46,.9))}}
.awning{{position:absolute;top:0;left:0;display:block}}
.frame{{position:absolute;inset:0;padding:{pt}px {pr}px {pb}px {pl}px;display:flex;flex-direction:column}}
.head,.foot{{display:flex;justify-content:space-between;align-items:center;flex:none;direction:ltr;
  font-family:'Anek',sans-serif;font-size:{30 * unit:.1f}px;font-weight:600}}
.tag{{display:flex;align-items:stretch;border:{3 * unit:.1f}px solid {fg};font-size:{29 * unit:.1f}px;line-height:1}}
.tag span{{padding:{13 * unit:.1f}px {17 * unit:.1f}px {9 * unit:.1f}px}} .tag b{{background:{fg};color:{bg if not s.get('image') or s.get('image_side') else '#15172E'};padding:{13 * unit:.1f}px {15 * unit:.1f}px {9 * unit:.1f}px;font-weight:800}}
.page{{margin-left:auto;opacity:.75}} .arrow{{width:{66 * unit:.0f}px}}
.body{{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:{'flex-end' if layout in ('cover', 'quote') or s.get('image') else 'center'};
  gap:calc(34*var(--u)*var(--k));padding:{26 * unit:.0f}px 0 {44 * unit:.0f}px;direction:{'rtl' if rtl else 'ltr'};overflow:hidden}}
.ln{{display:block}} .title,.text,.sub,li,.kicker,h3{{isolation:isolate;word-spacing:{'.16em' if rtl else 'normal'}}}
h1,h2,h3{{font-weight:{title_w};text-wrap:balance}}
.title{{font-size:calc(92*var(--u)*var(--k));line-height:{lh_title};font-stretch:{stretch};letter-spacing:{'-.012em' if lang == 'en' else '0'}}}
.title.xl{{font-size:calc({150 if not landscape else 138}*var(--u)*var(--k))}}
.title.quote{{font-weight:{600 if lang != 'ur' else 400};font-stretch:100%;font-size:calc(84*var(--u)*var(--k));line-height:{max(lh_title, 1.16)}}}
.sub{{font-size:calc(50*var(--u)*var(--k));line-height:{lh_text};font-weight:500;max-width:94%}}
.sub,.text,.note,li{{text-wrap:pretty}}
.text,.note{{font-size:calc(47*var(--u)*var(--k));line-height:{lh_text};font-weight:450}}
.note{{opacity:.8;font-size:calc(40*var(--u)*var(--k))}}
.kicker{{font-size:calc(54*var(--u)*var(--k));line-height:{lh_text};font-weight:650}}
.num{{font-family:'Anek';font-weight:800;font-size:calc(150*var(--u)*var(--k));line-height:.8;font-stretch:80%;color:{mark if name != 'chalk' else '#2142D8'}}}
.big{{font-family:'Anek',{fam};font-weight:800;font-stretch:80%;font-size:calc(330*var(--u)*var(--k));line-height:.86;letter-spacing:-.02em;color:{mark if name != 'chalk' else '#2142D8'};white-space:nowrap}}
ul,ol{{list-style:none;display:flex;flex-direction:column;gap:calc({8 if rtl else 22}*var(--u)*var(--k));counter-reset:c}}
li{{font-size:calc(51*var(--u)*var(--k));line-height:{lh_text};font-weight:500;padding-inline-start:1.15em;position:relative;counter-increment:c}}
li::before{{content:"";position:absolute;inset-inline-start:0;top:{'.92em' if rtl else '.36em'};width:.5em;height:.5em;background:{mark if name != 'chalk' else '#2142D8'}}}
ol li{{padding-inline-start:1.35em}} ol li::before{{content:counter(c);width:auto;height:auto;background:none;top:0;font-family:'Anek';font-weight:800;color:{mark if name != 'chalk' else '#2142D8'}}}
.cols{{display:grid;grid-template-columns:1fr 1fr;gap:{26 * unit:.0f}px}}
.col{{border:{3 * unit:.1f}px solid {fg};padding:{28 * unit:.0f}px}} .col.b{{background:{fg};color:{bg}}}
.col h3{{font-size:calc(52*var(--u)*var(--k));line-height:{max(lh_title, 1.1)};margin-bottom:.45em}}
.col li{{font-size:calc(39*var(--u)*var(--k));padding-inline-start:0}} .col li::before{{display:none}}
mark{{background:{mark if lang != 'en' else f'linear-gradient({mark},{mark}) 0 100%/100% 84% no-repeat'};color:{mark_fg};padding:{'0 .18em' if rtl else '.06em .14em 0'};-webkit-box-decoration-break:clone;box-decoration-break:clone;position:relative;z-index:-1}}
mark.k{{white-space:nowrap}}
.cap{{position:absolute;left:{pl}px;right:{pr}px;bottom:{pb + 40}px;text-align:center;font-weight:800;
  font-size:calc({104 if rtl else 78}*var(--u)*var(--k));word-spacing:{'.16em' if rtl else 'normal'};line-height:{max(lh_title, 1.12)};color:#F7F8FC;direction:{'rtl' if rtl else 'ltr'}}}
.cap .ln{{isolation:isolate;display:inline-block;background:rgba(21,23,46,.86);padding:.12em .28em .04em}}
"""
    inner = body_html(s)
    main = inner if clear else f'<div class="frame">{header}<div class="body">{inner}</div>{foot}</div>'
    script = """
const B=document.querySelector('.body')||document.querySelector('.cap');
function over(){const r=B.getBoundingClientRect();
  if(B.scrollHeight>B.clientHeight+2||B.scrollWidth>B.clientWidth+2)return true;
  for(const e of B.querySelectorAll('.ln,mark')){const q=e.getBoundingClientRect();
    if(q.right>r.right+2||q.left<r.left-2||q.top<r.top-6||q.bottom>r.bottom+6)return true}
  return false}
const KMAX=%KMAX%;let k=KMAX;
// Short text may grow to fill the slide, long text shrinks until it fits.
function loose(){if(k<=1)return false;let h=0;for(const c of B.children)h+=c.getBoundingClientRect().height;
  return h>B.clientHeight*.7}
window.fit=async()=>{await document.fonts.ready;document.body.style.setProperty('--k',k);
  while(k>.36&&(over()||loose())){k-=.02;document.body.style.setProperty('--k',k)}
  return {k:Math.round(k*100)/100,bad:over(),lines:document.querySelectorAll('.ln').length}};
window.setT=(t,gap,dur)=>{document.querySelectorAll('.ln').forEach((e,i)=>{
  let p=Math.min(1,Math.max(0,(t-i*gap)/dur));p=1-Math.pow(1-p,3);
  e.style.opacity=p;e.style.transform=p<1?`translateY(${(1-p)*46}px)`:'none'})};
""".replace("%KMAX%", str(kmax))
    page_html = (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>design</title><style>{css}</style></head>'
                 f'<body>{photo}{awn}{main}<script>{script}</script></body></html>')
    return page_html, w, h, clear


# ---------- turning HTML into pictures ----------

NODE_DRIVER = r"""
const fs=require('fs');const {chromium}=require('playwright');
(async()=>{const jobs=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));const b=await chromium.launch();const res=[];
for(const j of jobs){const p=await b.newPage({viewport:{width:j.w,height:j.h}});await p.goto('file://'+j.html);
const f=await p.evaluate(()=>window.fit());res.push(f);
const shots=j.frames||[{png:j.png}];
for(const s of shots){if(s.t!==undefined)await p.evaluate(a=>window.setT(...a),[s.t,j.gap,j.dur]);
await p.screenshot({path:s.png,omitBackground:!!j.clear});}
await p.close();}
await b.close();console.log(JSON.stringify(res));})().catch(e=>{console.error(e);process.exit(1)});
"""


def word_count(s):
    parts = [s.get(k) or "" for k in ("title", "sub", "text", "number")] + list(s.get("items", []))
    for side in ("left", "right"):
        parts += [s.get(side, {}).get("title", ""), *s.get(side, {}).get("items", [])]
    return sum(len(str(p).split()) for p in parts)


def shoot(jobs):
    """Each job: html, w, h, clear, and png or frames[{t,png}]. Returns fit info per job."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sync_playwright = None
    if sync_playwright:
        res = []
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            for j in jobs:
                p = b.new_page(viewport={"width": j["w"], "height": j["h"]})
                p.goto("file://" + j["html"])
                res.append(p.evaluate("window.fit()"))
                for s in j.get("frames") or [{"png": j["png"]}]:
                    if "t" in s:
                        p.evaluate("a=>window.setT(...a)", [s["t"], j["gap"], j["dur"]])
                    p.screenshot(path=s["png"], omit_background=bool(j.get("clear")))
                p.close()
            b.close()
        return res
    if shutil.which("node"):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "d.js").write_text(NODE_DRIVER)
            (Path(td) / "jobs.json").write_text(json.dumps(jobs))
            r = subprocess.run(["node", f"{td}/d.js", f"{td}/jobs.json"], capture_output=True, text=True)
        if r.returncode == 0:
            return json.loads(r.stdout.strip().splitlines()[-1])
        err = r.stderr.strip().splitlines()
        print("Node Playwright failed:", err[-1] if err else "unknown error", file=sys.stderr)
    raise RuntimeError("no browser")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pdf", action="store_true", help="also join all slides into one PDF (LinkedIn carousel)")
    ap.add_argument("--sheet", action="store_true", help="also make one overview image of every slide")
    ap.add_argument("--urdu-font")
    a = ap.parse_args()

    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    base = Path(a.spec).resolve().parent
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    slides = spec.get("slides") or [spec]
    urdu = find_urdu_font(a.urdu_font or spec.get("urdu_font"))
    name = spec.get("name", Path(a.spec).stem)

    jobs, pngs = [], []
    work = tempfile.mkdtemp()
    for i, s in enumerate(slides):
        doc, w, h, clear = slide_html(spec, s, i, len(slides), base, urdu)
        hp = Path(work) / f"{name}-{i + 1:02d}.html"
        hp.write_text(doc, encoding="utf-8")
        png = out / (f"{name}-{i + 1:02d}.png" if len(slides) > 1 else f"{name}.png")
        jobs.append({"html": str(hp), "png": str(png), "w": w, "h": h, "clear": clear})
        pngs.append(png)
    try:
        fits = shoot(jobs)
    except RuntimeError:
        for j in jobs:
            shutil.copy(j["html"], out)
        sys.exit("No browser found, so I saved the designs as HTML files instead. They open in any browser.\n"
                 "To get PNGs: pip install playwright && playwright install chromium")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    trouble = False
    for png, f, s in zip(pngs, fits, slides):
        note, words = "", word_count(s)
        if f["bad"]:
            note, trouble = "  <-- TEXT IS CUT OFF. Remove words.", True
        elif f["k"] < MIN_COMFORT:
            note, trouble = f"  <-- text shrank to {round(f['k'] * 100)}%. Too small on a phone. Cut words or split the slide.", True
        elif words > MAX_WORDS:
            note, trouble = f"  <-- {words} words. People skip slides over {MAX_WORDS}. Cut it or split it in two.", True
        print(f"{png}{note}")

    if a.pdf or a.sheet:
        from PIL import Image
        ims = [Image.open(p).convert("RGB") for p in pngs]
        if a.pdf:
            pdf = out / f"{name}.pdf"
            ims[0].save(pdf, save_all=True, append_images=ims[1:], resolution=150)
            print(pdf)
        if a.sheet:
            cols = min(4, len(ims))
            tw = 420
            ths = [im.resize((tw, round(im.height * tw / im.width))) for im in ims]
            rh = max(t.height for t in ths)
            rows = -(-len(ths) // cols)
            sh = Image.new("RGB", (cols * (tw + 16) + 16, rows * (rh + 16) + 16), "#888")
            for n, t in enumerate(ths):
                sh.paste(t, (16 + (n % cols) * (tw + 16), 16 + (n // cols) * (rh + 16)))
            sp = out / f"{name}-overview.png"
            sh.save(sp)
            print(sp)
    sys.exit(2 if trouble else 0)


if __name__ == "__main__":
    main()

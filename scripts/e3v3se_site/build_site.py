#!/usr/bin/env python3
"""Build the website from the READMEs: one page per language, same content as the repository.

usage: build_site.py OUTDIR      (needs python3-markdown)
README.md -> OUTDIR/index.html, README.<code>.md -> OUTDIR/<code>/index.html, images copied.
Links to repository files point to GitHub; links between READMEs point to the pages.
"""
import html, os, re, shutil, sys
import markdown

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
REPO = "https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display"
SITE = "https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/"
LANGS = [("en", "English"), ("ar", "العربية"), ("zh", "简体中文"), ("de", "Deutsch"), ("ru", "Русский"),
         ("fr", "Français"), ("tr", "Türkçe"), ("es", "Español"), ("it", "Italiano"), ("pt", "Português"),
         ("ja", "日本語"), ("ko", "한국어")]
COPY = {"en": "Copy", "ar": "نسخ", "zh": "复制", "de": "Kopieren", "ru": "Копировать", "fr": "Copier",
        "tr": "Kopyala", "es": "Copiar", "it": "Copia", "pt": "Copiar", "ja": "コピー", "ko": "복사"}
COPIED = {"en": "Copied", "ar": "نُسخ", "zh": "已复制", "de": "Kopiert", "ru": "Скопировано", "fr": "Copié",
          "tr": "Kopyalandı", "es": "Copiado", "it": "Copiato", "pt": "Copiado", "ja": "コピーしました", "ko": "복사됨"}

CSS = """
:root{--page:#1e1e20;--card:#28282b;--head:#333337;--line:#3a3a3f;--text:#dbdbdc;--dim:#9a9aa0;
--primary:#2196f3;--nozzle:#ff5858;--bed:#1ec5ff;color-scheme:dark}
*{box-sizing:border-box}
html{background:var(--page);color:var(--text);font:16px/1.6 "IBM Plex Sans","IBM Plex Sans Arabic",
"Noto Sans",system-ui,-apple-system,"Segoe UI",sans-serif}
body{margin:0}
a{color:#64b5f6}a:hover{color:#90caf9}
:focus-visible{outline:2px solid var(--primary);outline-offset:2px}
header{position:sticky;top:0;z-index:2;background:rgba(30,30,32,.94);backdrop-filter:blur(6px);
border-bottom:1px solid var(--line)}
.bar{max-width:1080px;margin:0 auto;padding:.55rem 1.25rem;display:flex;gap:1rem;align-items:center;
flex-wrap:wrap}
.brand{font-weight:600;color:var(--text);text-decoration:none;white-space:nowrap}
.brand b{display:inline-block;width:.55rem;height:1rem;background:var(--primary);margin-inline-end:.5rem;
vertical-align:-2px;border-radius:2px}
nav.langs{display:flex;flex-wrap:wrap;gap:.15rem .6rem;font-size:.85rem;margin-inline-start:auto}
nav.langs a{color:var(--dim);text-decoration:none}nav.langs a[aria-current]{color:var(--text);
border-bottom:2px solid var(--primary)}
main{max-width:1080px;margin:0 auto;padding:1.5rem 1.25rem 4rem}
.hero{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:2.5rem;align-items:start}
.hero .device{background:#111;border:10px solid #2a2a2d;border-radius:14px;box-shadow:0 0 0 1px #3a3a3f}
.hero .device img{display:block;width:100%;height:auto;border-radius:2px}
.hero figure{max-width:300px}.hero .caption{color:var(--dim);font-size:.8rem;margin-top:.6rem}
h1{font-size:2rem;line-height:1.2;margin:.2rem 0 1rem;font-weight:600;letter-spacing:-.01em}
h2{font-size:1.3rem;margin:2.6rem 0 .8rem;padding-top:.4rem;border-top:1px solid var(--line);font-weight:600}
p,li{max-width:46rem}
code{font-family:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.9em;
background:var(--card);padding:.1em .35em;border-radius:4px}
pre{position:relative;direction:ltr;text-align:left;background:var(--card);border:1px solid var(--line);
border-left:3px solid var(--primary);border-radius:6px;padding:.85rem 5.5rem .85rem 1rem;overflow-x:auto}
pre code{background:none;padding:0;font-size:.92rem}
pre button{position:absolute;top:.5rem;right:.5rem;font:inherit;font-size:.8rem;color:var(--text);
background:var(--head);border:1px solid var(--line);border-radius:4px;padding:.2rem .6rem;cursor:pointer}
pre button:hover{border-color:var(--primary)}
table{border-collapse:collapse;width:100%;font-size:.92rem;margin:1rem 0;display:block;overflow-x:auto}
th,td{border-bottom:1px solid var(--line);padding:.45rem .7rem;text-align:start;vertical-align:top}
th{background:var(--head);font-weight:600}
td code{white-space:nowrap}
footer{border-top:1px solid var(--line);color:var(--dim);font-size:.85rem}
footer .bar{padding:1rem 1.25rem}
[dir=rtl] pre button{right:.5rem;left:auto}
@media (max-width:600px){pre{padding:2.5rem 1rem .85rem}pre code{font-size:.85rem}}
@media (max-width:820px){.hero{grid-template-columns:1fr}.hero .device{max-width:300px}h1{font-size:1.6rem}}
"""

JS = """
for(const pre of document.querySelectorAll('pre')){const b=document.createElement('button');
b.type='button';b.textContent=document.documentElement.dataset.copy;b.addEventListener('click',async()=>{
await navigator.clipboard.writeText(pre.querySelector('code').innerText.trim());
b.textContent=document.documentElement.dataset.copied;setTimeout(()=>b.textContent=document.documentElement.dataset.copy,1600)});
pre.appendChild(b)}
"""


def page_url(code):
    return "" if code == "en" else code + "/"


def rewrite_links(body, code):
    """Repository-relative links -> GitHub; README links -> the matching page; images -> /images."""
    up = "" if code == "en" else "../"

    def fix(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r"^(https?:|mailto:|#)", url):
            return m.group(0)
        rm = re.match(r"^README(?:\.([a-z]{2}))?\.md$", url)
        if rm:
            return '%s="%s%s"' % (attr, up, page_url(rm.group(1) or "en"))
        if url.startswith("e3v3se_docs/images/"):
            return '%s="%simages/%s"' % (attr, up, url.split("/")[-1])
        kind = "tree" if os.path.isdir(os.path.join(ROOT, url)) else "blob"
        return '%s="%s/%s/master/%s"' % (attr, REPO, kind, url)
    return re.sub(r'(href|src)="([^"]+)"', fix, body)


def render(code, name, outdir):
    src = os.path.join(ROOT, "README.md" if code == "en" else "README.%s.md" % code)
    text = open(src, encoding="utf-8").read()
    text = re.sub(r"<!--.*?-->\n", "", text, flags=re.S)
    lines = text.split("\n")
    if lines and "README" in lines[0] and "|" in lines[0]:      # language bar: replaced by the nav
        lines = lines[1:]
    # GitHub-only direction wrappers; the page sets dir itself and code blocks are always ltr
    lines = [l for l in lines if l.strip() not in ('<div dir="rtl">', '<div dir="ltr">', "</div>")]
    text = "\n".join(lines)
    md = markdown.Markdown(extensions=["tables", "fenced_code"])
    body = rewrite_links(md.convert(text), code)
    # hero: title, intro, demo picture side by side
    m = re.match(r"\s*(<h1>.*?</h1>)(.*?)(<p><img[^>]*></p>)\s*(<p><em>.*?</em></p>)", body, re.S)
    if m:
        h1, intro, img, cap = m.groups()
        cap = re.sub(r"</?(p|em)>", "", cap)
        body = ('<section class="hero"><div>%s%s</div><figure style="margin:0"><div class="device">%s</div>'
                '<figcaption class="caption">%s</figcaption></figure></section>' % (h1, intro, img[3:-4], cap)) + body[m.end():]
    title = re.sub(r"<[^>]+>", "", m.group(1) if m else "Ender 3 V3 SE")
    desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (m.group(2) if m else ""))).strip()[:200]
    rtl = code == "ar"
    up = "" if code == "en" else "../"
    nav = " ".join('<a href="%s%s" hreflang="%s" lang="%s"%s>%s</a>' % (
        up, page_url(c), c, c, ' aria-current="page"' if c == code else "", html.escape(n)) for c, n in LANGS)
    alts = "\n".join('<link rel="alternate" hreflang="%s" href="%s%s">' % (c, SITE, page_url(c)) for c, _ in LANGS)
    out = """<!doctype html>
<html lang="{code}" dir="{dir}" data-copy="{copy}" data-copied="{copied}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{site}{path}">
{alts}
<link rel="alternate" hreflang="x-default" href="{site}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Crect x='3' y='1' width='10' height='8' rx='1.5' fill='%232196f3'/%3E%3Cpath d='M5 9h6l-2 4H7z' fill='%232196f3'/%3E%3C/svg%3E">
<style>{css}</style>
</head>
<body>
<header><div class="bar"><a class="brand" href="{up}{path}"><b aria-hidden="true"></b>Ender 3 V3 SE · Klipper</a>
<nav class="langs" aria-label="Language">{nav}</nav></div></header>
<main>
{body}
</main>
<footer><div class="bar"><a href="{repo}">GitHub</a>&nbsp;·&nbsp;GPLv3</div></footer>
<script>{js}</script>
</body>
</html>
""".format(code=code, dir="rtl" if rtl else "ltr", copy=COPY[code], copied=COPIED[code], title=html.escape(title),
           desc=html.escape(desc), site=SITE, path=page_url(code), alts=alts, css=CSS, up=up, nav=nav, body=body,
           repo=REPO, js=JS)
    d = os.path.join(outdir, page_url(code))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(out)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for code, name in LANGS:
        render(code, name, out)
    img = os.path.join(out, "images")
    os.makedirs(img, exist_ok=True)
    for f in os.listdir(os.path.join(ROOT, "e3v3se_docs", "images")):
        shutil.copy(os.path.join(ROOT, "e3v3se_docs", "images", f), img)
    open(os.path.join(out, ".nojekyll"), "w").close()
    print("site:", out, len(LANGS), "pages")


if __name__ == "__main__":
    main()

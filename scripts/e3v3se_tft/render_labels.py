#!/usr/bin/env python3
"""Arabic versions of Creality's stock label pictures, same size and style as the English
originals, for the German slots (index + 200). The stock screen program then shows Arabic on
every stock menu when the driver selects language library 6.
usage: render_labels.py STOCKPICS_DIR ar_labels.json OUTDIR -> OUTDIR/<index>.png + manifest.json
"""
import glob, json, os, sys
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "IBMPlexSansArabic-%s.otf")
def font(size, w="Medium"):
    return ImageFont.truetype(FONT % w, size, layout_engine=ImageFont.Layout.RAQM)

def analyse(im):
    px = list(im.get_flattened_data()) if hasattr(im, 'get_flattened_data') else list(im.getdata()); w, h = im.size
    bg = Counter([im.getpixel((0, 0)), im.getpixel((w - 1, 0)), im.getpixel((0, h - 1)), im.getpixel((w - 1, h - 1))]).most_common(1)[0][0]
    far = [p for p in px if sum(abs(a - b) for a, b in zip(p, bg)) > 200]
    dist = lambda p: sum(abs(a - b) for a, b in zip(p, bg))
    common = [(c, n) for c, n in Counter(far).most_common(30) if n >= 3]
    fg = max(common, key=lambda cn: dist(cn[0]))[0] if common else (255, 255, 255)
    xs = [i % w for i, p in enumerate(px) if sum(abs(a - b) for a, b in zip(p, bg)) > 120]
    if not xs: return bg, fg, "center", 4
    l, r = min(xs), w - 1 - max(xs)
    return bg, fg, ("center" if abs(l - r) <= max(6, w // 12) else "start"), max(2, min(l, 10))

def wrap(text, f, maxw, d):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=f, direction="rtl", language="ar") <= maxw or not cur: cur = t
        else: lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines

def render(src, text):
    im = Image.open(src).convert("RGB"); w, h = im.size
    bg, fg, align, margin = analyse(im)
    out = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(out)
    title, _, body = text.partition("|") if "|" in text else ("", "", text)
    kw = {"direction": "rtl", "language": "ar"}
    top = 0
    if title and h >= 100:                                   # popup: "Tips" band at the top
        d.text((w / 2, 16), title, font=font(16, "SemiBold"), fill=fg, anchor="mm", **kw); top = 32
    elif title:                                              # small box: title is the first line
        body = title + " " + body if body else title
    avail_h = h - top - 2
    start = min(20, (int(h * 0.45) + 4) if h >= 28 else (int(h * 0.5) + 5)) if h <= 40 else 17
    for size in range(start, 7, -1):
        f = font(size)
        lines = wrap(body, f, w - 2 * margin - 2, d)
        lh = int(size * 1.35)
        y0 = top + (avail_h - len(lines) * lh) / 2 + lh / 2
        pos = []
        for k, line in enumerate(lines):
            y = y0 + k * lh
            pos.append(((w / 2, y), "mm") if align == "center" else ((w - 1 - margin, y), "rm"))
        boxes = [d.textbbox(xy, line, font=f, anchor=an, **kw) for line, (xy, an) in zip(lines, pos)]
        if all(b[0] >= 0 and b[1] >= top and b[2] <= w and b[3] <= h for b in boxes):
            break
    else:
        raise SystemExit("label %s does not fit even at 8 px: %r" % (src, text))
    for line, (xy, an) in zip(lines, pos):
        d.text(xy, line, font=f, fill=fg, anchor=an, **kw)
    return out

if __name__ == "__main__":
    pics, labels, out = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3]
    os.makedirs(out, exist_ok=True); man = {}
    for k, text in sorted(labels.items(), key=lambda kv: int(kv[0])):
        i = int(k); src = glob.glob(os.path.join(pics, "%04d_*.png" % i))[0]
        p = os.path.join(out, "%d.png" % (i + 200)); render(src, text).save(p); man[str(i + 200)] = p
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=0)
    print(len(man), "Arabic labels ->", out)

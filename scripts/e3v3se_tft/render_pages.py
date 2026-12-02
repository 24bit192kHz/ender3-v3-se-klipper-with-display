#!/usr/bin/env python3
"""Static page backgrounds for the custom tjc.tft (redesign geometry, English + a second language).

Each page is rendered twice: 'normal' and 'sel' (every menu row drawn selected). The driver
draws the normal page with one 'pic', then moves the selection with two 'xpic' crops (old row
from normal, new row from sel), so labels are never drawn on the panel - any language, any font.
Second language: E3V3SE_LANG (default ar). Its pictures use the "ar" slot names, so every build
has the same index map. Arabic pages mirror the layout right-to-left; text is shaped with
HarfBuzz (Pillow + Raqm). Other languages take their words from translations.json.
usage: render_pages.py OUTDIR   -> OUTDIR/<page>_<lang>_<state>.png + pages.json (index map)
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

def rgb(c):
    return (((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)

PAGE, CARD, HEAD, PRIMARY = rgb(0x18E4), rgb(0x2945), rgb(0x3186), rgb(0x24BE)
TEXT, DIM, NOZZLE, BED, WHITE = rgb(0xDEDB), rgb(0x8C51), rgb(0xFACB), rgb(0x1E3F), (255, 255, 255)
W, H = 240, 320
FONTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
HERE = os.path.dirname(os.path.abspath(__file__))
L2 = os.environ.get("E3V3SE_LANG", "ar")            # second language of this build (ISO code)
# code: (native name, font family). E3V3SE Sans SC/JP/KR = renamed subsets of IBM Plex Sans (fonts/subset_cjk.py)
LANGS = {"ar": ("العربية", "IBMPlexSansArabic"), "de": ("Deutsch", "IBMPlexSans"),
         "es": ("Español", "IBMPlexSans"), "fr": ("Français", "IBMPlexSans"), "it": ("Italiano", "IBMPlexSans"),
         "pt": ("Português", "IBMPlexSans"), "ru": ("Русский", "IBMPlexSans"), "tr": ("Türkçe", "IBMPlexSans"),
         "zh": ("简体中文", "E3V3SESansSC"), "ja": ("日本語", "E3V3SESansJP"), "ko": ("한국어", "E3V3SESansKR")}
if L2 not in LANGS:
    raise SystemExit("E3V3SE_LANG must be one of " + ", ".join(sorted(LANGS)))
RTL2 = L2 == "ar"
CUR = "en"                                           # slot being rendered: "en" or "ar" (= L2)
TR = json.load(open(os.path.join(HERE, "translations.json"), encoding="utf-8"))
MISSING = set()

def tr(en, ar=None):
    """Text for the second-language slot: Arabic as written in the code, others from translations.json."""
    if L2 == "ar":
        return en if ar is None else ar
    t = TR.get(en, {}).get(L2)
    if not t:
        MISSING.add(en); return en
    return t

def font(size, weight="Medium", slot=None):
    fam = "IBMPlexSansArabic" if (slot or CUR) == "en" else LANGS[L2][1]
    return ImageFont.truetype(os.path.join(FONTDIR, "%s-%s.otf" % (fam, weight)), size, layout_engine=ImageFont.Layout.RAQM)

def rtl(lang):
    return lang == "ar" and RTL2

def rtlkw(lang):
    return {"direction": "rtl", "language": "ar"} if rtl(lang) else {}

def fitted(d, xy, txt, size, weight, anchor, box, **kw):
    """Largest font (from size down to 8) whose text fits box; English and Arabic keep their size."""
    for sz in range(size, 7, -1):
        f = font(size if CUR == "en" or RTL2 else sz, weight)
        l, t, r, b = d.textbbox(xy, txt, font=f, anchor=anchor, **kw)
        if l >= box[0] and t >= box[1] and r <= box[2] and b <= box[3]:
            return f
        if CUR == "en" or RTL2:
            break
    return f

STR = {
    "en": {"title": "Ender 3 V3 SE", "thermals": "Thermals", "nozzle": "Nozzle", "bed": "Bed",
           "menu": ["Print", "Prepare", "Control", "Misc", "More"]},
    "ar": {"title": "Ender 3 V3 SE", "thermals": "الحرارة", "nozzle": "الفوهة", "bed": "السرير",
           "menu": ["طباعة", "تجهيز", "التحكم", "متفرقات", "المزيد"]},
}
if L2 != "ar":
    STR["ar"] = {"title": "Ender 3 V3 SE", "thermals": tr("Thermals"), "nozzle": tr("Nozzle"), "bed": tr("Bed"),
                 "menu": [tr(m) for m in STR["en"]["menu"]]}
MENU_Y0, MENU_H = 202, 23

CLIP_ERRORS = []

def check_fit(d, xy, txt, f, anchor, box, where, **kw):
    """Text must sit inside box (x0, y0, x1, y1) with 1 px to spare: no clipped glyphs, ever."""
    l, t, r, b = d.textbbox(xy, txt, font=f, anchor=anchor, **kw)
    if l < box[0] or t < box[1] or r > box[2] or b > box[3]:
        CLIP_ERRORS.append("%s: %r bbox %s outside %s" % (where, txt, (l, t, r, b), box))

class P:
    """Painter with layout mirroring for RTL: boxes and text anchors flip around x."""
    def __init__(s, lang):
        s.lang, s.rtl = lang, rtl(lang)
        s.im = Image.new("RGB", (W, H), PAGE); s.d = ImageDraw.Draw(s.im)
    def X(s, x0, x1):
        return (W - 1 - x1, W - 1 - x0) if s.rtl else (x0, x1)
    def rect(s, x0, y0, x1, y1, c):
        a, b = s.X(x0, x1); s.d.rectangle([a, y0, b, y1], fill=c)
    def text(s, x, y, txt, size, c, weight="Medium", box_h=16):
        kw = {"direction": "rtl", "language": "ar"} if s.rtl and any("؀" <= ch <= "ۿ" for ch in txt) else {}
        if s.rtl:   # x is the LTR left edge -> right edge in RTL
            xy, anchor = (W - 1 - x, y + box_h / 2), "rm"
        else:
            xy, anchor = (x, y + box_h / 2), "lm"
        f = fitted(s.d, xy, txt, size, weight, anchor, (0, y, W, y + box_h), **kw)
        check_fit(s.d, xy, txt, f, anchor, (0, y, W, y + box_h), "page text", **kw)
        s.d.text(xy, txt, font=f, fill=c, anchor=anchor, **kw)

def home(lang, sel):
    t = STR[lang]; p = P(lang)
    p.text(8, 4, t["title"], 15, TEXT, "SemiBold")
    p.rect(0, 26, 239, 45, HEAD); p.rect(0, 46, 239, 108, CARD)
    p.text(8, 28, t["thermals"], 14, TEXT, "SemiBold")
    for i, (name, col) in enumerate(((t["nozzle"], NOZZLE), (t["bed"], BED))):
        y = 48 + i * 30
        p.rect(6, y + 2, 9, y + 17, col)
        p.text(16, y + 1, name, 15, TEXT, box_h=21)                # free to y+21, power bar at y+22
        p.rect(6, y + 22, 230, y + 23, HEAD)          # empty power bar track
    p.rect(0, 112, 239, 131, HEAD); p.rect(0, 132, 239, 196, CARD)
    for i, lab in enumerate(t["menu"]):
        y = MENU_Y0 + i * MENU_H
        if sel:
            p.rect(4, y, 235, y + MENU_H - 3, PRIMARY)
        # the selection crop copies rows y..y+MENU_H-3: the label must sit inside that band
        p.text(16, y, lab, 15, WHITE if sel else TEXT, "SemiBold" if sel else "Medium", box_h=MENU_H - 2)
    return p.im

OK, WARN, ERR = rgb(0x4D6A), rgb(0xFC60), rgb(0xF22A)
WORDS = {   # small pictures: (w, h, bg, color, align) per key; text per language
    "chip_idle": (80, 22, PAGE, DIM, {"en": "Idle", "ar": "خامل"}),
    "chip_ready": (80, 22, PAGE, OK, {"en": "Ready", "ar": "جاهز"}),
    "chip_heating": (80, 22, PAGE, WARN, {"en": "Heating", "ar": "يسخّن"}),
    "chip_printing": (80, 22, PAGE, PRIMARY, {"en": "Printing", "ar": "يطبع"}),
    "chip_paused": (80, 22, PAGE, WARN, {"en": "Paused", "ar": "متوقف"}),
    "jobt_job": (120, 20, HEAD, TEXT, {"en": "Job", "ar": "المهمة"}),
    "jobt_last": (120, 20, HEAD, TEXT, {"en": "Last job", "ar": "آخر مهمة"}),
    "js_completed": (128, 16, CARD, OK, {"en": "Completed", "ar": "اكتملت"}),
    "js_cancelled": (128, 16, CARD, ERR, {"en": "Cancelled", "ar": "ملغاة"}),
    "js_error": (128, 16, CARD, ERR, {"en": "Error", "ar": "خطأ"}),
    "js_interrupted": (128, 16, CARD, ERR, {"en": "Interrupted", "ar": "توقفت فجأة"}),
    "js_printing": (128, 16, CARD, PRIMARY, {"en": "Printing", "ar": "تُطبع الآن"}),
    "js_paused": (128, 16, CARD, WARN, {"en": "Paused", "ar": "متوقفة مؤقتًا"}),
    "js_ready": (128, 16, CARD, DIM, {"en": "Ready to print", "ar": "جاهزة للطباعة"}),
    "js_none": (200, 16, CARD, DIM, {"en": "No print yet", "ar": "لا توجد طباعة بعد"}),
}

def word(key, lang):
    w, h, bg, col, txt = WORDS[key]
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im)
    t = txt["en"] if lang == "en" else tr(txt["en"], txt["ar"])
    size = 12 if h <= 16 else (14 if key.startswith("title") else 15)
    weight = "SemiBold" if key.startswith(("jobt", "title")) else "Medium"
    f = font(size, weight)
    asc, desc = f.getmetrics()
    # baseline so the font's full ascent (Arabic marks) and descent (deep tails) both fit
    base = h - 4 if h <= 16 else min(h - 1 - desc * 0.75, (h + asc - desc) / 2 + 1)
    kw = rtlkw(lang)
    if rtl(lang):
        x, anchor = w - 1 - (8 if key.startswith(("jobt", "title", "hdr")) else 0), "rs"
    elif key.startswith("chip"):
        x, anchor = w - 1, "rs"
    elif key.startswith("title"):
        x, anchor = 8, "ls"
    else:
        x, anchor = (8 if key.startswith(("jobt", "hdr")) else 0), "ls"   # hdr sits at x=0: panel cut the L
    f = fitted(d, (x, base), t, size, weight, anchor, (0, 0, w, h), **kw)
    check_fit(d, (x, base), t, f, anchor, (0, 0, w, h), "word " + key + "_" + lang, **kw)
    d.text((x, base), t, font=f, fill=col, anchor=anchor, **kw)
    return im

def lang_prompt(sel_row):
    """First-boot language choice (both languages on one page)."""
    p = P("en"); d = p.d
    k2 = rtlkw("ar")
    d.text((120, 40), "Language", font=font(20, "SemiBold", "en"), fill=TEXT, anchor="mm")
    d.text((120, 70), tr("Language", "اللغة"), font=font(20, "SemiBold", "ar"), fill=TEXT, anchor="mm", **k2)
    for i, (lab, slot, kw) in enumerate((("English", "en", {}), (LANGS[L2][0], "ar", k2))):
        y = 130 + i * 48
        on = i == sel_row
        d.rectangle([20, y, 219, y + 40], fill=PRIMARY if on else CARD)
        d.text((120, y + 20), lab, font=font(18, "SemiBold", slot), fill=WHITE if on else TEXT, anchor="mm", **kw)
    d.text((120, 290), "Turn to choose, press to confirm", font=font(12), fill=DIM, anchor="mm")
    return p.im

BTN = rgb(0x4A49)
PSTR = {"en": {"left": "left", "elapsed": "elapsed", "layer": "Layer", "cols": ["Z", "Speed", "Flow", "Fan"],
               "btn": ["Tune", "Pause", "Stop", "Parts"], "resume": "Resume"},
        "ar": {"left": "المتبقي", "elapsed": "المنقضي", "layer": "الطبقة", "cols": ["Z", "السرعة", "التدفق", "المروحة"],
               "btn": ["ضبط", "إيقاف", "إنهاء", "الأجزاء"], "resume": "متابعة"}}
if L2 != "ar":
    _e = PSTR["en"]
    PSTR["ar"] = {"left": tr(_e["left"]), "elapsed": tr(_e["elapsed"]), "layer": tr(_e["layer"]),
                  "cols": ["Z"] + [tr(c) for c in _e["cols"][1:]], "btn": [tr(b) for b in _e["btn"]],
                  "resume": tr(_e["resume"])}

def print_page(lang, sel):
    t, s2 = STR[lang], PSTR[lang]; p = P(lang)
    p.rect(0, 26, 239, 45, HEAD); p.rect(0, 46, 239, 278, CARD)
    p.text(112, 94, s2["left"], 11, DIM, box_h=20)               # slot 94..113, value at 114
    p.rect(8, 152, 231, 157, HEAD)                               # progress track
    p.text(8, 158, s2["elapsed"], 10, DIM, box_h=18)             # slot 158..175, row at 176
    p.text(112, 138, s2["layer"], 10, DIM, box_h=14)             # slot 138..151, track at 152
    for i, (name, col) in enumerate(((t["nozzle"], NOZZLE), (t["bed"], BED))):
        y = 176 + i * 26
        p.rect(6, y + 2, 9, y + 17, col); p.text(16, y + 1, name, 14, TEXT, box_h=20)   # free to y+21
        p.rect(6, y + 22, 230, y + 23, HEAD)
    for i, lab in enumerate(s2["cols"]):
        p.text(8 + i * 58, 229, lab, 12, DIM, box_h=17)          # free 229..245, values at 246
    for i, lab in enumerate(s2["btn"]):
        x0 = 4 + i * 58
        p.rect(x0, 286, x0 + 54, 315, PRIMARY if sel else BTN)
        a, b = p.X(x0, x0 + 54)
        kw = rtlkw(lang)
        bf = fitted(p.d, ((a + b) / 2, 301), lab, 13 if len(lab) > 6 else 14, "SemiBold", "mm", (a, 286, b, 316), **kw)
        check_fit(p.d, ((a + b) / 2, 301), lab, bf, "mm", (a, 286, b, 316), "print button", **kw)
        p.d.text(((a + b) / 2, 301), lab, font=bf, fill=WHITE if sel else TEXT, anchor="mm", **kw)
    return p.im

def resume_btn(lang, sel):
    im = Image.new("RGB", (55, 30), PRIMARY if sel else BTN); d = ImageDraw.Draw(im)
    kw = rtlkw(lang)
    f = fitted(d, (27, 15), PSTR[lang]["resume"], 13, "SemiBold", "mm", (0, 0, 55, 30), **kw)
    check_fit(d, (27, 15), PSTR[lang]["resume"], f, "mm", (0, 0, 55, 30), "resume", **kw)
    d.text((27, 15), PSTR[lang]["resume"], font=f, fill=WHITE if sel else TEXT, anchor="mm", **kw)
    return im

WORDS.update({
    "title_printing": (150, 22, PAGE, TEXT, {"en": "Printing", "ar": "الطباعة"}),
    "title_paused": (150, 22, PAGE, WARN, {"en": "Paused", "ar": "متوقفة مؤقتًا"}),
})

VSTR = {"en": {"labels": ["Time", "Fil.", "Layer", "Height", "Slicer"], "btn": ["Print", "Back"], "head": "Preview"},
        "ar": {"labels": ["الوقت", "الفتيل", "الطبقة", "الارتفاع", "البرنامج"], "btn": ["طباعة", "رجوع"], "head": "معاينة"}}
if L2 != "ar":
    _v = VSTR["en"]
    VSTR["ar"] = {"labels": [tr(x) for x in _v["labels"]], "btn": [tr(x) for x in _v["btn"]], "head": tr(_v["head"])}

def preview_page(lang, sel):
    t, v = STR[lang], VSTR[lang]; p = P(lang)
    p.rect(0, 26, 239, 45, HEAD); p.rect(0, 46, 239, 278, CARD)
    p.text(8, 27, v["head"], 14, TEXT, "SemiBold", box_h=18)
    for i, lab in enumerate(v["labels"]):
        p.text(112, 52 + i * 19, lab, 12, DIM, box_h=18)          # values at x=168 (8 chars)
    for i, (name, col) in enumerate(((t["nozzle"], NOZZLE), (t["bed"], BED))):
        y = 200 + i * 30
        p.rect(6, y + 2, 9, y + 17, col); p.text(16, y + 1, name, 15, TEXT, box_h=21)
        p.rect(6, y + 22, 230, y + 23, HEAD)
    for i, lab in enumerate(v["btn"]):
        x0 = 4 + i * 118
        p.rect(x0, 286, x0 + 113, 315, PRIMARY if sel else BTN)
        a, b = p.X(x0, x0 + 113)
        kw = rtlkw(lang)
        bf = fitted(p.d, ((a + b) / 2, 301), lab, 15, "SemiBold", "mm", (a, 286, b, 316), **kw)
        check_fit(p.d, ((a + b) / 2, 301), lab, bf, "mm", (a, 286, b, 316), "preview button", **kw)
        p.d.text(((a + b) / 2, 301), lab, font=bf, fill=WHITE if sel else TEXT, anchor="mm", **kw)
    return p.im

WORDS.update({
    "title_printfile": (150, 22, PAGE, TEXT, {"en": "Print file?", "ar": "طباعة الملف؟"}),
})

WORDS.update({
    "title_objects": (150, 22, PAGE, TEXT, {"en": "Objects", "ar": "الأجزاء"}),
    "title_macros": (150, 22, PAGE, TEXT, {"en": "Macros", "ar": "الماكروهات"}),
    "chip_confirm": (80, 22, PAGE, WARN, {"en": "confirm?", "ar": "تأكيد؟"}),
    "chip_sent": (80, 22, PAGE, OK, {"en": "sent", "ar": "تم الإرسال"}),
    "hdr_layer": (90, 20, HEAD, TEXT, {"en": "Layer", "ar": "الطبقة"}),
})

def row_word(text_ar, text_en, bg, col, w, h, lang):
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im)
    small = h <= 16
    t = text_en if lang == "en" else tr(text_en, text_ar)
    kw = rtlkw(lang)
    m = 2 if small else 8
    if small:   # state words sit at the right end of the row in both languages
        xy, an = (w - m, h / 2), "rm"
    else:
        xy, an = ((w - 1 - m, h / 2), "rm") if rtl(lang) else ((m, h / 2), "lm")
    f = fitted(d, xy, t, 11 if small else 14, "Medium", an, (0, 0, w, h), **kw)
    check_fit(d, xy, t, f, an, (0, 0, w, h), "row word " + t, **kw)
    d.text(xy, t, font=f, fill=col, anchor=an, **kw)
    return im

ROWWORDS = {   # name -> (ar, en, bg, color, w, h)
    "back_norm": ("رجوع", "Back", PAGE, TEXT, 232, 20),
    "back_sel": ("رجوع", "Back", PRIMARY, WHITE, 232, 20),
    "st_excluded_norm": ("مستبعد", "excluded", PAGE, DIM, 64, 16),
    "st_excluded_sel": ("مستبعد", "excluded", PRIMARY, WHITE, 64, 16),
    "st_printing_norm": ("قيد الطباعة", "printing", PAGE, DIM, 64, 16),
    "st_printing_sel": ("قيد الطباعة", "printing", PRIMARY, WHITE, 64, 16),
}

# "More" hub words come from the driver itself (single source): klippy/extras/fl_more.py
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("fl_more", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "klippy", "extras", "fl_more.py"))
FLM = _ilu.module_from_spec(_spec); _spec.loader.exec_module(FLM)
for _k, (_en, _ar) in FLM.TITLES.items():
    WORDS["title_" + _k] = (150, 22, PAGE, TEXT, {"en": _en, "ar": _ar})
if L2 != "ar":       # More hub rows and values: second-language text from translations.json
    for _tab in (FLM.LABELS, FLM.VALUES):
        for _k in list(_tab):
            _tab[_k] = (_tab[_k][0], tr(_tab[_k][0], _tab[_k][1]))

def list_word(text, lang, w, sel, value=False):
    """Row label (150x20) or value (80x20) on the list-row background, normal or selected."""
    bg = PRIMARY if sel else PAGE
    im = Image.new("RGB", (w, 20), bg); d = ImageDraw.Draw(im)
    kw = rtlkw(lang)
    right = rtl(lang) != value               # en label: left; en value: right; RTL mirrored
    m = 4 if value else 8
    xy, an = ((w - 1 - m, 9), "rm") if right else ((m, 9), "lm")
    f = fitted(d, xy, text, 13 if value else 14, "Medium", an, (0, 0, w, 20), **kw)
    check_fit(d, xy, text, f, an, (0, 0, w, 20), "list word " + text, **kw)
    d.text(xy, text, font=f, fill=WHITE if sel else (DIM if value else TEXT), anchor=an, **kw)
    return im

def boot_screen():
    """Full-screen picture shown from power-on until Klipper draws (replaces the blue wave)."""
    im = Image.new("RGB", (W, H), PAGE); d = ImageDraw.Draw(im)
    cx = W // 2
    # hotend mark: cooling fins, heat break, heater block, nozzle, and the line it just laid
    for y in (66, 73, 80, 87):
        d.rectangle((cx - 17, y, cx + 17, y + 3), fill=DIM)
    d.rectangle((cx - 3, 91, cx + 3, 99), fill=DIM)
    d.rounded_rectangle((cx - 20, 99, cx + 20, 121), 3, fill=PRIMARY)
    d.polygon([(cx - 9, 121), (cx + 9, 121), (cx + 3, 133), (cx - 3, 133)], fill=PRIMARY)
    d.rectangle((cx - 44, 137, cx - 1, 140), fill=PRIMARY)
    d.rectangle((cx + 1, 137, cx + 44, 140), fill=HEAD)
    d.text((cx, 172), "Ender 3 V3 SE", font=font(22, "SemiBold", "en"), fill=TEXT, anchor="mm")
    d.text((cx, 198), "Klipper", font=font(15, slot="en"), fill=DIM, anchor="mm")
    d.text((cx, 276), "Starting", font=font(13, slot="en"), fill=DIM, anchor="mm")
    d.text((cx, 296), tr("Starting", "جارٍ التشغيل"), font=font(13, slot="ar"), fill=DIM, anchor="mm", **rtlkw("ar"))
    return im


PAGES = {"home": home, "print": print_page, "preview": preview_page}

REG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index_registry.json")

class Registry(dict):
    """Append-only picture numbering: a name keeps its slot forever (flashed screens and the
    driver's page map must never disagree); new names take the next free slot."""
    def take(self, name):
        if name not in self:
            self[name] = max(list(self.values()) + [799]) + 1
        return self[name]

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    reg = Registry(json.load(open(REG)) if os.path.exists(REG) else {})
    index = {}
    for page, fn in PAGES.items():
        for lang in ("en", "ar"):
            CUR = lang
            for state in ("normal", "sel"):
                name = "%s_%s_%s" % (page, lang, state)
                fn(lang, state == "sel").save(os.path.join(out, name + ".png"))
                index[name] = reg.take(name)
    for key in WORDS:
        for lang in ("en", "ar"):
            CUR = lang
            name = "%s_%s" % (key, lang); word(key, lang).save(os.path.join(out, name + ".png")); index[name] = reg.take(name)
    CUR = "en"
    for r in (0, 1):
        name = "lang_%d" % r; lang_prompt(r).save(os.path.join(out, name + ".png")); index[name] = reg.take(name)
    for lang in ("en", "ar"):
        CUR = lang
        for st in (0, 1):
            name = "resume_%s_%s" % (lang, "sel" if st else "normal"); resume_btn(lang, st).save(os.path.join(out, name + ".png")); index[name] = reg.take(name)
    for tab, pre, w, val in ((FLM.LABELS, "rl", 150, False), (FLM.VALUES, "v", 80, True)):
        for key, texts in tab.items():
            for li, lang in enumerate(("en", "ar")):
                CUR = lang
                for sel in (0, 1):
                    name = "%s_%s_%s_%s" % (pre, key, lang, "s" if sel else "n")
                    list_word(texts[li], lang, w, sel, val).save(os.path.join(out, name + ".png")); index[name] = reg.take(name)
    for key, (ta, te, bg, col, w, h) in ROWWORDS.items():
        for lang in ("en", "ar"):
            CUR = lang
            name = "%s_%s" % (key, lang); row_word(ta, te, bg, col, w, h, lang).save(os.path.join(out, name + ".png")); index[name] = reg.take(name)
    boot_screen().save(os.path.join(out, "boot.png"))      # picture 0, not in the page index
    if MISSING:
        raise SystemExit("MISSING %s TRANSLATIONS:\n  " % L2 + "\n  ".join(sorted(MISSING)))
    if CLIP_ERRORS:
        raise SystemExit("CLIPPED TEXT:\n  " + "\n  ".join(CLIP_ERRORS))
    json.dump(index, open(os.path.join(out, "pages.json"), "w"), indent=1)
    if L2 == "ar":       # the registry only grows from the reference (Arabic) build
        json.dump(dict(reg), open(REG, "w"), indent=1)
    print(len(index), "pictures ->", out)

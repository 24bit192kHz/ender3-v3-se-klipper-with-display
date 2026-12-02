#!/usr/bin/env python3
"""Build a custom tjc.tft for the Ender 3 V3 SE screen from Creality's stock file.

Keeps Creality's screen program, fonts and every picture outside the reusable range
byte-identical. Picture slots REUSE_LO..REUSE_HI-1 (German .. Korean language labels, never
used when the UI language is English) are freed (4x2 black) and our own images are stored in
them at ANY size. Pictures are drawn at runtime with native 'pic x,y,<index>' (native dip).

usage: tftbuild.py STOCK.tft MANIFEST.json OUT.tft
MANIFEST: {"pictures": {"<index>": "path/to/image.png", ...}}
Format code: tjc_tft_lib.py (naedioba / Clark Scheff / Max Zuidberg, GPLv3).
"""
import json, os, struct, sys, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tjclib", os.path.join(HERE, "tjc_tft_lib.py"))
L = importlib.util.module_from_spec(spec); sys.argv, _a = [sys.argv[0]], sys.argv; spec.loader.exec_module(L); sys.argv = _a
from PIL import Image

REUSE_LO, REUSE_HI = 600, 2400
# German overflow labels Creality stored at the end of the English block: only the German UI
# (library 6) draws them, so they carry Arabic too (verified on the panel 12-01: lib 6 pic 10 -> 586)
EXTRA = set(range(583, 600))
# picture 0 = the full-screen boot image shown from power-on until the host draws (stock: blue wave)
BOOT_IDX = 0
STOCK_SHA256 = "b1285d519ddf26fef386ea8dbf7a91e56b21a8b052caabeae384243f8693ccd0"   # official V1.1.0 TJC_SET


def build(stock_path, manifest, out_path):
    import hashlib
    raw = open(stock_path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != STOCK_SHA256:
        raise SystemExit("not the official V1.1.0 stock tjc.tft (sha256 mismatch)")
    t = L.TFT(raw); d = t.d
    want = {int(k): v for k, v in manifest.get("pictures", {}).items()}
    keep_lo, keep_hi = manifest.get("keep", [0, 0])         # a stock label block left untouched
    for idx in want:
        if idx == BOOT_IDX:
            continue                     # boot picture: replaced in place (240x320, boot flag kept)
        if not (REUSE_LO <= idx < REUSE_HI or idx in EXTRA):
            raise SystemExit("picture index %d outside the reusable range %d..%d" % (idx, REUSE_LO, REUSE_HI - 1))
    blank = L.rle_encode(b"\x00\x00" * 8, 4, 2)
    ents = t.entries(); chunks = []
    for e in ents:
        idx = e[4]
        if idx in want:
            spec = want[idx]
            path, flag = (spec, 100) if isinstance(spec, str) else (spec["path"], int(spec.get("flag", 100)))
            img = Image.open(path).convert("RGB")
            w, h = img.size
            if idx == BOOT_IDX:
                if (w, h) != (240, 320):
                    raise SystemExit("boot picture must be exactly 240x320, got %dx%d" % (w, h))
                flag = e[1]                  # keep the boot picture's own flag (96)
            if not (1 <= w <= 240 and 1 <= h <= 320):
                raise SystemExit("picture %d: %dx%d does not fit the 240x320 screen" % (idx, w, h))
            c = L.rle_encode(L.img_to_rgb565(img), w, h)
            e[6], e[7] = w, h
            e[1] = flag
        elif REUSE_LO <= idx < REUSE_HI and not keep_lo <= idx < keep_hi:
            c = blank; e[6], e[7] = 4, 2; e[1] = 100
        else:
            c = t.chunk(e)
        chunks.append(c)
    table_size = 24 * len(ents); blob = bytearray(); off = table_size
    for e, c in zip(ents, chunks):
        e[5], e[8] = off, len(c); off += len(c)
    for e in ents: blob += struct.pack("<4BIIHHII", *e)
    for c in chunks: blob += c
    fonts = bytes(d[t.font_start:t.font_start + t.sections[t.font_sec][1]])
    new_font_start = t.pic_start + len(blob)
    used_end = new_font_start + len(fonts)
    if used_end > t.res_end:
        raise SystemExit("resources overflow by %d bytes" % (used_end - t.res_end))
    region = bytearray(d[L.RES_START:t.pic_start]) + blob + fonts
    region += bytes(t.res_end - L.RES_START - len(region))
    d[L.RES_START:t.res_end] = region
    t.sections[t.pic_sec][1] = len(blob)
    t.sections[t.font_sec][0] = new_font_start - L.RES_START
    for i, s in enumerate(t.sections): struct.pack_into("<III", d, L.RES_START + 12 * i, *s)
    t.h2[12] = new_font_start
    d[0xC8:0x18C] = L.h2_encrypt(t.h2)
    struct.pack_into("<I", d, 0x18C, L.ncrc(d[0xC8:0x18C]))
    struct.pack_into("<I", d, 0x44, L.ncrc(d[L.RES_START:t.res_end]))
    struct.pack_into("<I", d, 0xC4, L.ncrc(d[:0xC4]))
    struct.pack_into("<I", d, len(d) - 4, L.ncrc(d[:-4]) ^ (d[0x03] ^ d[0x2E] ^ d[0x3C]))
    open(out_path, "wb").write(d)
    return verify(raw, bytes(d), want, (keep_lo, keep_hi)), t.res_end - used_end


def verify(stock, built, want, keep=(0, 0)):
    """Independent re-read: CRCs, sizes, untouched pictures byte-identical, ours decode exactly."""
    a, b = L.TFT(stock), L.TFT(built)
    errs = []
    if len(stock) != len(built): errs.append("file size changed")
    if stock[b.res_end:-4] != built[b.res_end:-4]: errs.append("program region changed")
    if stock[:0xC8][:0x40] != built[:0xC8][:0x40]: errs.append("header 1 fields changed")
    ea, eb = a.entries(), b.entries()
    if len(ea) != len(eb): errs.append("picture count changed")
    for x, y in zip(ea, eb):
        idx = x[4]
        if idx in want:
            spec = want[idx]
            path, flag = (spec, 100) if isinstance(spec, str) else (spec["path"], int(spec.get("flag", 100)))
            img = Image.open(path).convert("RGB")
            if L.rle_decode(b.chunk(y), y[6], y[7]) != L.img_to_rgb565(img): errs.append("picture %d decodes wrong" % idx)
        elif not (REUSE_LO <= idx < REUSE_HI or idx in EXTRA) or keep[0] <= idx < keep[1]:
            if (x[6], x[7]) != (y[6], y[7]) or a.chunk(x) != b.chunk(y): errs.append("picture %d changed" % idx)
    fa = stock[a.font_start:a.font_start + a.sections[a.font_sec][1]]
    fb = built[b.font_start:b.font_start + b.sections[b.font_sec][1]]
    if fa != fb: errs.append("fonts changed")
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()) as o:
        ok = b.check()
    if ok is False or "ERR" in o.getvalue().upper() or "FAUX" in o.getvalue().upper(): errs.append("CRC check: " + o.getvalue().strip())
    return errs


if __name__ == "__main__":
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    errs, margin = build(sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3])
    print("free resource bytes left: %d" % margin)
    if errs: raise SystemExit("VERIFY FAILED:\n  " + "\n  ".join(errs))
    print("verified: CRCs ok, program/fonts/other pictures identical, new pictures decode exactly")

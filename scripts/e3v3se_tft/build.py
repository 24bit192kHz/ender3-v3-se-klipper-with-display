#!/usr/bin/env python3
"""Build the custom screen file (tjc.tft) for the Ender 3 V3 SE display.

usage: build.py STOCK_TJC.tft [OUT.tft]

Set E3V3SE_PICS=<dir> to keep the rendered pictures there (the offline tests use them).

STOCK_TJC.tft is Creality's official V1.1.0 screen file (TJC_SET/tjc.tft from the Ender 3 V3 SE
firmware download); its sha256 is checked. Creality's program, fonts and English pictures stay
byte-identical. Picture slots 600-2399 (unused language labels) receive:
  600-799   Arabic versions of the stock labels (shown when the driver selects library 6)
  800-      the driver's pages and words (index map = klippy/extras/e3v3se_pages.json)
Picture 0, the boot screen, is replaced in place by a matching design.
Requires Python 3 with Pillow built with libraqm (Arabic shaping).
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PAGES_JSON = os.path.join(HERE, "..", "..", "klippy", "extras", "e3v3se_pages.json")


def run(*args):
    subprocess.run([sys.executable] + list(args), check=True)


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    stock = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) == 3 else os.path.join(HERE, "build", "TJC_SET", "tjc.tft")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    work = os.environ.get("E3V3SE_PICS") or tempfile.mkdtemp(prefix="e3v3se_tft-")
    os.makedirs(work, exist_ok=True)
    stockpics, labels, pages = (os.path.join(work, d) for d in ("stockpics", "ar_labels", "pages"))

    run(os.path.join(HERE, "tjc_tft_lib.py"), "extract", stock, stockpics)
    run(os.path.join(HERE, "render_labels.py"), stockpics, os.path.join(HERE, "ar_labels.json"), labels)
    run(os.path.join(HERE, "render_pages.py"), pages)

    index = json.load(open(os.path.join(pages, "pages.json")))
    if index != json.load(open(PAGES_JSON)):
        raise SystemExit("page index differs from klippy/extras/e3v3se_pages.json: update the driver's copy")

    pics = dict(json.load(open(os.path.join(labels, "manifest.json"))))
    for i in range(583, 600):          # German overflow labels stored at the end of the English block
        if str(i + 200) in pics:
            pics[str(i)] = pics[str(i + 200)]
    for name, idx in index.items():
        pics[str(idx)] = os.path.join(pages, name + ".png")
    pics["0"] = os.path.join(pages, "boot.png")      # boot screen (replaces Creality's blue wave)
    manifest = os.path.join(work, "manifest.json")
    json.dump({"pictures": pics}, open(manifest, "w"))
    run(os.path.join(HERE, "tftbuild.py"), stock, manifest, out)
    print("screen file:", out)


if __name__ == "__main__":
    main()

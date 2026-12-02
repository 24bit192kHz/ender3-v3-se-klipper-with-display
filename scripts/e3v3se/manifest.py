#!/usr/bin/env python3
"""Write manifest.json for a release directory (klipper-c13.bin, klipper-c14.bin, tjc-<lang>.tft).

usage: manifest.py DIR TAG
The installer (scripts/e3v3se/e3v3se) reads it to decide whether the board firmware and the screen
file are current: firmware version strings come from the data dictionary inside each image.
"""
import hashlib, json, os, re, sys, zlib


def fw_info(path):
    b = open(path, "rb").read()
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", b):
        try:
            d = zlib.decompressobj().decompress(b[m.start():])
        except zlib.error:
            continue
        if b'"version"' in d:
            j = json.loads(d[:d.rindex(b"}") + 1])
            return {"file": os.path.basename(path), "version": j["version"], "mcu": j["config"].get("MCU")}
    raise SystemExit("no data dictionary in " + path)


def main():
    d, tag = sys.argv[1], sys.argv[2]
    files = sorted(f for f in os.listdir(d) if re.match(r"(klipper-c1[34]\.bin|tjc-[a-z]{2}\.tft)$", f))
    man = {"tag": tag,
           "firmware": {b: fw_info(os.path.join(d, "klipper-%s.bin" % b)) for b in ("c13", "c14")},
           "sha256": {f: hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest() for f in files}}
    json.dump(man, open(os.path.join(d, "manifest.json"), "w"), indent=1)
    with open(os.path.join(d, "SHA256SUMS"), "w") as s:
        for f in files:
            s.write("%s  %s\n" % (man["sha256"][f], f))
    print("manifest.json: %d files, firmware %s" % (len(files), man["firmware"]["c13"]["version"]))


if __name__ == "__main__":
    main()

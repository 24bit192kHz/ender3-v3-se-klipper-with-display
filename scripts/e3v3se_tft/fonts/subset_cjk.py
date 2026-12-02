#!/usr/bin/env python3
"""Rebuild the subsetted CJK fonts after changing translations.json.
usage: subset_cjk.py PLEX_DIR   (PLEX_DIR holds the unzipped ibm-plex-sans-sc / -jp / -kr releases)
Keeps ASCII plus every character the zh / ja / ko translations and language names use.
The subsets are modified versions of IBM Plex Sans SC/JP/KR (SIL OFL 1.1, Reserved Font Name
"Plex"), so they are renamed "E3V3SE Sans SC/JP/KR" as the licence requires."""
import glob, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
tr = json.load(open(os.path.join(HERE, "..", "translations.json"), encoding="utf-8"))
names = {"zh": "简体中文", "ja": "日本語", "ko": "한국어"}
for code, fam in (("zh", "SC"), ("ja", "JP"), ("ko", "KR")):
    chars = set(chr(c) for c in range(0x20, 0x7F)) | set(names[code]) | set("？！、。：（）")
    for v in tr.values():
        chars |= set(v.get(code, ""))
    for weight in ("Medium", "SemiBold"):
        src = [p for p in glob.glob(os.path.join(sys.argv[1], "**", "IBMPlexSans%s-%s.otf" % (fam, weight)), recursive=True)
               if "unhinted" in p or "hinted" not in p][0]
        out = os.path.join(HERE, "E3V3SESans%s-%s.otf" % (fam, weight))
        subprocess.run([sys.executable, "-m", "fontTools.subset", src, "--text=" + "".join(sorted(chars)),
                        "--layout-features=*", "--output-file=" + out], check=True)
        from fontTools.ttLib import TTFont
        f = TTFont(out); family = "E3V3SE Sans " + fam
        for rec in f["name"].names:
            if rec.nameID in (1, 16): rec.string = family
            elif rec.nameID == 4: rec.string = "%s %s" % (family, weight)
            elif rec.nameID == 6: rec.string = "E3V3SESans%s-%s" % (fam, weight)
            elif rec.nameID == 3: rec.string = "E3V3SESans%s-%s subset" % (fam, weight)
        if "CFF " in f:
            f["CFF "].cff.fontNames = ["E3V3SESans%s-%s" % (fam, weight)]
        f.save(out)
        print(out, os.path.getsize(out), "bytes,", len(chars), "chars")

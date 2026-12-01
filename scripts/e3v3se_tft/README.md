# Screen file builder

Builds the custom `tjc.tft` for the Ender 3 V3 SE screen (TJC3224T132) from Creality's official
V1.1.0 screen file, on Linux, without Windows tools.

```sh
python3 scripts/e3v3se_tft/build.py /path/to/TJC_SET/tjc.tft out/tjc.tft
```

- Input: `TJC_SET/tjc.tft` from Creality's Ender 3 V3 SE firmware download (sha256 checked).
- Creality's program, fonts and English pictures stay byte-identical; picture slots 600-2399 (unused
  language labels) receive the Arabic labels (600-799) and the driver's pages (800+).
- Output is verified by an independent re-read (CRCs, untouched pictures, exact decode of new ones).
- `index_registry.json` is append-only: a picture keeps its slot forever, so flashed screens and
  `klippy/extras/e3v3se_pages.json` never disagree. The build fails if they differ.
- Needs Python 3 and Pillow with libraqm (Arabic shaping). Fonts: IBM Plex Sans Arabic in `fonts/`
  (SIL Open Font License 1.1, see `fonts/OFL.txt`).
- `tjc_tft_lib.py`: TJC format code by naedioba, Clark Scheff and Max Zuidberg (GPLv3,
  `COPYING-tjc_tft_tool`).

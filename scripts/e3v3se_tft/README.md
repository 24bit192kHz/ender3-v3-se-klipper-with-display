# Screen file builder

Builds the custom `tjc.tft` for the Ender 3 V3 SE screen (TJC3224T132) from Creality's official
V1.1.0 screen file, on Linux, without Windows tools.

```sh
E3V3SE_LANG=ar python3 scripts/e3v3se_tft/build.py /path/to/TJC_SET/tjc.tft out/tjc-ar.tft
```

`E3V3SE_LANG` picks the second language: `ar` (default), `zh`, `de`, `ru`, `fr`, `tr`, `es`, `it`, `pt`,
`ja`, `ko`. Arabic labels for the stock menus are rendered into the German slots; every other language
keeps Creality's own label block. Page words come from `translations.json`; text that does not fit
shrinks, and the build fails if it still does not fit or a translation is missing.

- Input: `TJC_SET/tjc.tft` from Creality's Ender 3 V3 SE firmware download (sha256 checked).
- Creality's program, fonts and English pictures stay byte-identical; picture slots 600-2399 (unused
  language labels) receive the Arabic labels (600-799) and the driver's pages (800+).
- Output is verified by an independent re-read (CRCs, untouched pictures, exact decode of new ones).
- `index_registry.json` is append-only: a picture keeps its slot forever, so flashed screens and
  `klippy/extras/e3v3se_pages.json` never disagree. The build fails if they differ.
- Needs Python 3 and Pillow with libraqm (Arabic shaping). Fonts in `fonts/`: IBM Plex Sans and IBM Plex
  Sans Arabic, plus E3V3SE Sans SC/JP/KR, renamed subsets of IBM Plex Sans SC/JP/KR made by
  `fonts/subset_cjk.py` (all SIL Open Font License 1.1, see `fonts/OFL.txt`). Rerun the subset script
  after changing Chinese, Japanese or Korean translations.
- `tjc_tft_lib.py`: TJC format code by naedioba, Clark Scheff and Max Zuidberg (GPLv3,
  `COPYING-tjc_tft_tool`).

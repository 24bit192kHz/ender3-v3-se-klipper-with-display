# Notes for contributors and coding agents

Klipper fork that drives the Ender 3 V3 SE stock screen (TJC3224, 240x320, serial through the
mainboard). Everything outside the paths below is upstream Klipper; keep changes there minimal.

## Map

| Path | What |
| --- | --- |
| `klippy/extras/e3v3se_display.py` | Driver: pages, keys, state, link pacing. `TJC3224.py` = wire protocol |
| `klippy/extras/fl_more.py`, `rd_job.py`, `rd_layers.py` | More menu, job data/thumbnails, layer preview |
| `klippy/extras/e3v3se_pages.json` | Picture ids of the custom pages; must match `scripts/e3v3se_tft/index_registry.json` |
| `scripts/e3v3se_tft/` | Builds the custom `tjc.tft` from Creality's file. All page words are pictures rendered here |
| `scripts/e3v3se_tft/translations.json` | UI words: English key -> `{code: text}` for de es fr it ja ko pt ru tr zh |
| `test/e3v3se_display/` | Offline tests: pixel model of the panel (`difftest.py`), fake printer (`fake.py`) |
| `scripts/e3v3se/` | Installer core `e3v3se` (install/update/check/detect), entry points `get.sh`, `get.ps1`, `proxmox-lxc.sh`; `detect.py`, `sdcard.py` (card inside the printer over USB), `manifest.py` |
| `scripts/e3v3se_site/` | Website builder and demo GIFs |
| `src/`, `test/configs/displayv3se*.config` | Board firmware: 255-byte screen bridge buffer (C13 STM32F103, C14 STM32F401) |

## Commands

```sh
test/e3v3se_display/run_all.sh                       # driver tests, no printer needed
E3V3SE_LANG=de python3 scripts/e3v3se_tft/build.py STOCK_TJC.tft out/tjc-de.tft
python3 scripts/e3v3se_site/build_site.py /tmp/site   # website
cp test/configs/displayv3se.config .config && make olddefconfig && make   # C13 firmware
python3 scripts/e3v3se/manifest.py DIR vYYYY.M.D            # release manifest (tags vYYYY.M.D)
```

`STOCK_TJC.tft` is `TJC_SET/tjc.tft` from Creality's Ender 3 V3 SE firmware download (sha256 checked).
Build needs Python 3, Pillow with libraqm.

## Rules

- Stock behaviour first: with `custom_tft: False` and stock board firmware everything must still work.
- Picture slots are append-only (`index_registry.json`): never reuse or move an id, flashed screens
  depend on them.
- New words: add the English key and every language to `translations.json`; the build fails on a
  missing or overflowing word. Chinese/Japanese/Korean changes need `fonts/subset_cjk.py`.
- Text drawn at runtime by the panel's built-in font is ASCII only: numbers, file names, units. Never
  draw English words on a non-English screen; use a picture or a neutral sign (`-`, `MCU`, `CPU`).
- Screen traffic while printing is paced (`TX_BUDGET_BUSY` = 40 bytes per 10 ms, `TJC3224.py`). Do not add per-frame redraws; redraw
  only changed regions.
- Hardware tests: never start prints, heat or move axes unless the person running you asked for it.
  `DISPLAY_FLASH` blocks the screen for about 18 minutes and only runs when idle.
- No personal data in commits, docs, GIFs or test fixtures: no hostnames, IPs, user names, real
  print file names or session links.
- Docs: `README.md` is the source; every `README.<code>.md` has the same sections in that language.
  Change all of them together. Website and GIFs are generated, see `scripts/e3v3se_site`.

## Adding a screen language

1. Builder: add the code to `LANGS` in `scripts/e3v3se_tft/render_pages.py` and a column in
   `translations.json`.
2. Driver: add it to `TFT_LANGS` in `e3v3se_display.py`. The page offset is 600 only when Creality's
   label block for that language overlaps the pages at 800+ (`STOCK_BLOCK`/`PAGE_OFFSET` in `build.py`).
3. Build, run `run_all.sh`, render the GIF, write `README.<code>.md`, add it to the language bar of
   every README and to `build_site.py`.

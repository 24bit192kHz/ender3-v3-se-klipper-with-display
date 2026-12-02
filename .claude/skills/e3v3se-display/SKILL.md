---
name: e3v3se-display
description: Work on the Ender 3 V3 SE stock-screen Klipper driver, its screen file builder, translations, installers, firmware or docs in this repository. Use when changing klippy/extras/e3v3se_display.py, TJC3224.py, fl_more.py, rd_*.py, scripts/e3v3se_tft, scripts/e3v3se, test/e3v3se_display or the READMEs, or when helping a user install, flash or configure it.
---

Read `AGENTS.md` first (map, commands, rules). Extra knowledge that is not obvious from the code:

- The panel is a TJC3224T132 behind the mainboard's serial bridge. The board firmware forwards
  replies every `bridge_query_time`; with stock firmware the bridge buffer is 192 bytes, with this
  fork's firmware 255 and reported to the driver. Link speed 230400 is negotiated at every start and
  falls back to 115200; after a power cut the driver re-detects the panel by itself.
- Custom pages are full-screen pictures in the screen file plus small runtime overlays
  (numbers, bars, thumbnails). A page that flashes or draws partially almost always means an overlay is
  sent before its picture finished; the driver waits for the panel's reply before the next bulk write.
- One screen file holds English plus one second language in the "ar" slot. `custom_tft_language`
  tells the driver which one; only Arabic is right to left.
- The driver's pages live at picture 800+, where Creality keeps its Russian (800) and French (1000)
  labels; those two builds move the pages up by 600 (`PAGE_OFFSET` in `build.py`, `TFT_LANGS` offset).
- Verify UI changes offline: `test/e3v3se_display/run_all.sh`; for pictures render a page with
  `difftest.py` helpers and look at the PNG. Demo GIFs: `scripts/e3v3se_site/gifs.sh`.
- Install and update for users: `curl -fsSL 24bit192khz.github.io/e3v3se|bash` (Debian/Ubuntu/Pi OS/
  Armbian, Proxmox -> LXC tagged `e3v3se`) or `irm 24bit192khz.github.io/e3v3se/w|iex` (Windows, WSL2).
  Other systems get "Not supported". All paths run one core, `scripts/e3v3se/e3v3se`
  (`install|update|check|detect`); running the line again is the update. Release `manifest.json` holds
  firmware versions and checksums.
- `detect.py`: stock Marlin answers `\nM115\n` at 115200; Klipper is identified at 250000
  (MCU, version, `SERIAL_BRIDGE_RX_BUFF_SIZE`). The port must be free (stop klipper).
- Firmware: C13 = `klipper-c13.bin` at the SD root; C14 = `klipper-c14.bin` in `STM32F4_UPDATE/`. The
  bootloader flashes a .bin whose name differs from the last one, only at power-on (not on reset); the
  board sometimes stays silent until one more power cycle. C13 on Klipper: `sdcard.py PORT rmbin + put
  BIN NAME` writes the printer's own card over USB. Stock Marlin cannot receive files over USB: keep a
  Klipper .bin on the card before switching a test board to Marlin.
- Releases: tags `vYYYY.M.D` (Moonraker parses them; `e3v3se-*` tags show version "?"), assets
  `klipper-c13.bin`, `klipper-c14.bin`, `tjc-<lang>.tft`, `manifest.json` (`scripts/e3v3se/manifest.py
  DIR TAG`). Build firmware from a clean clone of the tag (debian:12, gcc 12.2). A GitHub pre-release
  is used by the installer only with `E3V3SE_PRERELEASE=1`; promote it after the printer test.
- Upstream: merge `Klipper3d/klipper` master (remote `klipper3d`); keep this fork's modules
  (`e3v3se_display.py`, `prtouch.py`, serial bridge) compatible; run `test/e3v3se_display/run_all.sh`.
- Print macros: `scripts/e3v3se/macros.cfg` -> `e3v3se-macros.cfg` (replaced on update only while
  unchanged; not included if the user's config defines the same macro names). Fluidd client macros come
  from fluidd-core/fluidd-config. `printer.prtouch` has no status: test
  `printer.configfile.settings.prtouch`.

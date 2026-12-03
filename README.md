<!-- markdownlint-disable-next-line MD041 -->
**English** | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper for the Ender 3 V3 SE with the stock display

Klipper with full support for the Creality Ender 3 V3 SE's original screen, no hardware changes.
A redesigned interface in 12 languages, a Fluidd-style tools menu and a fast, paced screen link.
Fork of [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Website: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/)

![The screen during a print, rendered from the driver's output](e3v3se_docs/images/demo-en.gif)

*Rendered from the driver's real output by the test harness's model of the panel; a camera recording follows.*

## Install

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) and Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

No `curl` (minimal Debian or Ubuntu)? Install it first: `sudo apt install curl`.

Windows 10/11 (PowerShell as administrator):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

The command finds the printer on USB and checks what it runs:

- Klipper on a C13 board: the board firmware is updated over USB (written to the printer's own
  microSD card, then a power cycle).
- Creality's firmware, or a C14 board: the firmware file is prepared and the microSD card steps are
  shown; the install continues once the board answers with Klipper.
- Nothing on USB: it tells you what to check (power, data cable, port).

Then it installs Klipper (this fork), Moonraker and Fluidd, flashes the screen file in your language
(about 18 minutes) and checks the printer, the services and the screen link. Fluidd is then at
`http://<host>/`.

Run the same command again to update. On the machine itself, `e3v3se update` does the same and
`e3v3se check` runs the checks. If Klipper does not start after an update, the previous version is
restored.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: installed directly. An existing Klipper install (for example
  from KIAUH) is switched to this repository; an existing `printer.cfg` is kept.
- Proxmox VE host: a Debian container with the printer's USB port; the command updates it next time.
- Windows: WSL2 with Debian, the printer's USB port forwarded by usbipd-win. Windows asks for one
  restart; run the command again afterwards.
- Other systems (other Linux distributions, macOS, BSD) are not supported. A Raspberry Pi with
  Raspberry Pi OS Lite is the simplest host.

Options: `E3V3SE_LANG=de` (screen language), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, for example `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=de bash`.
Scripts: [scripts/e3v3se](scripts/e3v3se).

## Features

- Redesigned home, print and file-preview pages with the slicer thumbnail, time, filament and layer data
- Live layer preview while printing; an objects page to cancel single parts (exclude object)
- More menu: fans, speed, flow, pressure advance and retraction tuning, 3D bed mesh, timelapse, print
  history, console, system information
- English plus one of: Arabic (right to left), Chinese, German, Russian, French, Turkish, Spanish,
  Italian, Portuguese, Japanese, Korean. The language is asked once on first start and remembered
- Boot screen in the same style instead of Creality's blue wave
- Pages drawn from pictures stored in the screen, paced by the screen's own replies: no partial or
  flickering pages
- 230400 baud screen link, negotiated at every start; recovers by itself after a power cut
- Works with Creality's screen file and stock board firmware at a lower speed

## Board firmware

Download from the [releases page](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
The board version is under `Control > Info > Hardware version` on the stock firmware, or on the
mainboard label.

| Board | MCU | File | SD card location |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, 28 KiB bootloader | `klipper-c13.bin` | card root |
| CR4NS200320C14 | STM32F401, 64 KiB bootloader | `klipper-c14.bin` | folder `STM32F4_UPDATE` |

Rename the file to a name the board has not flashed before (for example `fw-20261202.bin`), copy it to
a FAT32 microSD card, insert the card and switch the printer on. Flashing takes about a minute.

Over USB (C13), with a FAT32 microSD card left in the printer:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Then switch the printer off and on and run `sudo systemctl start klipper`.

This firmware enlarges the screen bridge buffer from 192 to 255 bytes and reports the size to Klipper,
which then uses the full screen speed. Build it yourself with `make menuconfig` and
`test/configs/displayv3se.config` (C13) or `test/configs/displayv3se-c14.config` (C14).

## Screen file

The redesigned pages need a screen file from the release, one per second language: `tjc-ar.tft`,
`tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`, `tjc-it.tft`,
`tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Each holds English, that language and Creality's own labels
for it. Flash it from Klipper with the printer idle (about 18 minutes):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-de.tft
```

or copy it to `TJC_SET/tjc.tft` on a microSD card in the screen's slot. Then set `custom_tft: True`
and `custom_tft_language`. Creality's official screen file restores the stock look. To build the file
yourself, see [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Configuration

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: german

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Option | Default | Description |
| --- | --- | --- |
| `custom_tft` | `False` | Use the pages stored in the custom screen file |
| `custom_tft_language` | `arabic` | Second language of the flashed screen file: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` with this firmware | Screen link speed; `0` keeps 115200 |
| `bridge_query_time` | `0.005` | How often the board forwards screen replies, in seconds |
| `bridge_buffer` | read from the board | Only for boards with a 255 B build that does not report it |
| `language` | `english` | Language of Creality's screen file (without `custom_tft`) |
| `logging` | `False` | Verbose log of the screen link |

`[save_variables]` stores the language choice and the link speed. Menu macros:
`[e3v3se_display MACRO1]` sections with `label`, `gcode` and optional `icon`; they appear under
`Misc` and `More > Macros`.

Commands: `DISPLAY_LANGUAGE LANG=en|<language code>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (draw a page without key presses), `DISPLAY_TX` (link statistics),
`DISPLAY_REDRAW`.

Print macros (`e3v3se-macros.cfg`, added by the installer). Slicer start G-code:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

End G-code: `PRINT_END`. `PRINT_START` measures the Z offset with the PRTouch sensor as Creality's firmware does (`variable_auto_z_offset: 0` turns that off), homes, heats, probes a bed mesh of the print area and purges next to it; turn on object labels in the slicer. Also `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`; `PAUSE`, `RESUME` and `CANCEL_PRINT` come from Fluidd's client macros.

## Performance

Median time from request to finished page, measured on the panel (C13 board, this firmware, 230400
baud, custom screen file):

| Page | Time |
| --- | --- |
| Objects | 61 ms |
| System | 72 ms |
| Home | 75 ms |
| More | 82 ms |
| Print, file preview | 91-93 ms |
| Macros | 129 ms |
| History | 154 ms |
| Bed mesh (3D) | 169 ms |

With stock board firmware and Creality's screen file, pages take 0.2-0.7 s. While printing, screen
traffic is limited to 40 bytes per 10 ms so it does not compete with motion commands.

## What was tested

| Part | Status |
| --- | --- |
| Display driver, screen file, 230400 link, power-cut recovery | On a printer with a C13 board and the release firmware |
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) installed over USB by the installer, one power cycle; the driver reads the buffer size from the board |
| Screen file update (`DISPLAY_FLASH`) | Flashed while the link was at 230400; Arabic and Russian files checked on the panel |
| Stock firmware | Same printer with the large buffer disabled in software |
| `klipper-c14.bin` | Built from this source and checked offline; not yet flashed on a C14 board |
| Installer, printer detection | Klipper and stock Marlin told apart over USB; C13 recognised; a busy port or a printer that does not answer gives a clear hint |
| Installer, Proxmox | Fresh Debian 13 container: Klipper, Moonraker, Fluidd, screen file, checks; running the line again updated the same container |
| Installer, firmware update | Old Klipper firmware on a C13 replaced over USB (no card removal) after a power cycle; on stock Marlin the installer shows the microSD card steps |
| Print macros, PRTouch Z offset | Z offset measured by PRTouch on the printer (two readings 0.01 mm apart); the macros ran in Klipper's offline test mode (start, purge, filament change, end); no real print with them yet |
| Installer, existing installs | A jpcurti install with hand-copied files switched to this fork, and an install from the previous installer updated; own macros and printer.cfg kept |
| Installer, Linux hosts | Fresh Debian 12 and 13, Ubuntu 22.04 and 24.04 containers (as root and as a normal user); running the line again updated them |
| Installer, Windows | Windows 11 24H2 and tiny11 (fresh installs, no printer) with the first version of the Windows installer; Windows 10 before build 19044.2311 is asked to update. The current version has not been re-run on Windows yet |
| Other systems | Fedora, Arch and Alpine stop with a "not supported" message before downloading anything |

Reports are welcome in the issues.

## Development

- Offline tests against a pixel model of the panel: `test/e3v3se_display/run_all.sh`
- Screen file builder and translations: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- Demo GIFs and website: [scripts/e3v3se_site](scripts/e3v3se_site)
- Display driver: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Notes for contributors and coding agents: [AGENTS.md](AGENTS.md)

## Credits and license

Based on [Klipper](https://www.klipper3d.org/), [jpcurti's display support](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
the E4ST2W3ST serial bridge and [0xD34D's printer configuration](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, see [COPYING](COPYING). The screen file builder uses the TJC format code by naedioba, Clark
Scheff and Max Zuidberg (GPLv3) and the IBM Plex Sans fonts (SIL Open Font License 1.1; the Chinese,
Japanese and Korean subsets are renamed E3V3SE Sans as the licence requires). The custom screen file
contains Creality's screen program and fonts unchanged. Translations are welcome as pull requests.

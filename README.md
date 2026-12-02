<!-- markdownlint-disable-next-line MD041 -->
**English** | [العربية](README.ar.md)

# Klipper for the Ender 3 V3 SE with the stock display

Klipper with full support for the Creality Ender 3 V3 SE's original screen, no hardware changes.
Fork of [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display);
this version adds a redesigned interface, Arabic, a Fluidd-style tools menu and a faster display link.

## Features

- Boot screen in the same style instead of Creality's blue wave
- Redesigned home, print and file-preview pages with the slicer thumbnail, time, filament and layer data
- Live layer preview while printing, and an objects page to cancel single parts (exclude object)
- More menu: fans, speed/flow/pressure advance/retraction tuning, 3D bed mesh, timelapse, print history,
  console, system information
- English plus a second language: Arabic (right to left) or any language Creality ships (Chinese,
  German, Russian, French, Turkish, Spanish, Italian, Portuguese, Japanese, Korean). The language is
  asked once on first start and remembered
- Pages drawn from pictures stored in the screen and paced by the screen's own replies: no partial or
  flickering pages
- Optional 230400 baud screen link, negotiated at every start; recovers by itself after a power cut
- Works with the stock screen file and stock board firmware at a lower speed; the screen file and board
  firmware from this repository unlock the full design and speed

## Install

One command installs Klipper (this fork), Moonraker and Fluidd and adds the display configuration.

| System | Command |
| --- | --- |
| Raspberry Pi OS, Debian, Ubuntu, Armbian | `curl -fsSL https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/get.sh \| bash` |
| Proxmox VE host (creates an LXC container) | same command, as root on the host |
| Other Linux (Arch, Fedora, openSUSE, Alpine) | same command; uses Docker Compose |
| Windows 10/11 (WSL2 + usbipd) | `irm https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/get.ps1 \| iex` (PowerShell as administrator) |

Fluidd is then at `http://<host>/`. An existing Klipper installation (for example from KIAUH) is switched
to this repository; an existing `printer.cfg` is kept and only missing sections are added.
To choose the method yourself, set `E3V3SE_METHOD=native|docker|lxc`. The scripts are in
[scripts/e3v3se](scripts/e3v3se) and [docker/e3v3se](docker/e3v3se).

macOS cannot pass the printer's USB port to Klipper; use a Raspberry Pi or another Linux machine.

## Board firmware

Download from the [releases page](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
Find your board under `Control > Info > Hardware version` on the stock firmware, or on the label on the
mainboard.

| Board | MCU | File | SD card location |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, 28 KiB bootloader | `klipper-c13.bin` | card root |
| CR4NS200320C14 | STM32F401, 64 KiB bootloader | `klipper-c14.bin` | folder `STM32F4_UPDATE` |

Rename the file to a name the board has not flashed before (for example `fw-20261202.bin`), copy it to a
FAT32 microSD card, insert the card and switch the printer on. Flashing takes about a minute.

**Over USB (C13):** with a FAT32 microSD card left in the printer, Klipper can write the firmware to the
card and the bootloader installs it at the next power-on:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
# switch the printer off and on, then: sudo systemctl start klipper
```

The tool replaces the previous firmware file on the card. Not yet tried on C14.

This firmware enlarges the screen bridge buffer from 192 to 255 bytes and reports the size to Klipper,
which then sends to the screen at full rate and enables 230400 baud. Build it yourself with
`make menuconfig` using `test/configs/displayv3se.config` (C13) or `test/configs/displayv3se-c14.config`
(C14).

## Screen file (optional)

The redesigned pages need a custom screen file from the release. There is one per second language:
`tjc-ar.tft` (Arabic), `tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`,
`tjc-it.tft`, `tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Each holds English, that language and
Creality's own labels for it. Flash it from Klipper, with the printer idle (about 18 minutes):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-de.tft
```

or copy it to `TJC_SET/tjc.tft` on a microSD card in the screen's slot. Then set `custom_tft: True`
and `custom_tft_language` to the file's language.
Creality's official screen file restores the stock look. To build the file yourself from Creality's
official V1.1.0 screen file, see [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Configuration

```ini
[e3v3se_display]
custom_tft: True          # custom screen file is flashed (default False)
custom_tft_language: german   # second language of that file (default arabic)
language: english         # stock screen file only: english, portuguese, ...

[save_variables]          # stores the language choice and the link speed
filename: ~/printer_data/config/variables.cfg
```

| Option | Default | Description |
| --- | --- | --- |
| `custom_tft` | `False` | Use the pages stored in the custom screen file (redesign, Arabic) |
| `custom_tft_language` | `arabic` | Second language of the flashed screen file: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` with the 255 B firmware, else off | Screen link speed; `0` keeps 115200 |
| `bridge_query_time` | `0.005` | How often the board forwards screen replies, in seconds |
| `bridge_buffer` | read from the board | Only for boards with a 255 B build that does not report it |
| `language` | `english` | Language of the stock screen file |
| `logging` | `False` | Verbose log of the screen link |

Menu macros: `[e3v3se_display MACRO1]` sections with `label`, `gcode` and optional `icon`, as in the
original project; they appear under `Misc` and `More > Macros`.

Commands: `DISPLAY_LANGUAGE LANG=en|<second language code>|ask`, `DISPLAY_FLASH FILE=`, `DISPLAY_SHOW PAGE=` (draw a page
without key presses), `DISPLAY_TX` (link statistics), `DISPLAY_REDRAW`.

## Performance

Measured on the panel (C13 board, 255 B firmware, 230400 baud, custom screen file), median time from
request to finished page:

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

With the stock board firmware and stock screen file, pages take 0.2-0.7 s. Screen traffic is reduced to
40 B per 10 ms while printing, so it does not compete with motion commands.

## What was tested

| Part | Status |
| --- | --- |
| Display driver, screen file, 230400 link, power-cut recovery | On a printer with a C13 board running the release firmware |
| Release `klipper-c13.bin` | Flashed over USB with `flash-sdcard.sh`; the driver reads the buffer size from the board |
| Screen file update over USB (`DISPLAY_FLASH`) | Run while the link was at 230400: it switched to 115200, flashed, and returned to 230400 |
| Stock-firmware behaviour | Same printer with the large buffer disabled in software (48 B per 10 ms, 115200) |
| Release `klipper-c14.bin` | Built from this source; not yet flashed. The C14 build uses the C14 settings that ran upstream Klipper on a C14 board |
| One-line installer, Linux | Run in fresh throwaway containers (no printer attached): Proxmox LXC + Debian 13, Ubuntu 24.04 (native); Fedora 44, openSUSE 16, Arch, Alpine 3.24, Rocky 10 (Docker) |
| One-line installer, BSD | FreeBSD 15.1: stops with a clear message (Klipper's host software needs Linux) |
| Windows (WSL2 + usbipd) | Windows 11 24H2 and tiny11 (tiny11builder; no Store, no winget), fresh installs without printer: features enabled, restart, then WSL, Debian, usbipd-win, Klipper, Moonraker and Fluidd installed by the same command; Fluidd at http://localhost/ with Klipper connected; a second run is safe. Windows 10 before build 19044.2311: stops and asks for Windows Update |
| Switching an existing install | An upstream Klipper + Moonraker + Fluidd install (KIAUH layout) on Debian 13 was switched to this repository by the same command |

Reports are welcome in the issues.

## Development

- Offline tests against a pixel model of the panel: `test/e3v3se_display/run_all.sh`
- Screen file builder: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- Display driver: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`

## Credits and license

Based on [Klipper](https://www.klipper3d.org/), [jpcurti's display support](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
the E4ST2W3ST serial bridge and [0xD34D's printer configuration](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, see [COPYING](COPYING). The screen file builder uses the TJC format code by naedioba, Clark Scheff
and Max Zuidberg (GPLv3) and the IBM Plex Sans fonts (SIL Open Font License 1.1; the Chinese, Japanese and
Korean subsets are renamed E3V3SE Sans as the licence requires). Translations are welcome as pull requests
(`scripts/e3v3se_tft/translations.json`). The custom screen file
contains Creality's screen program and fonts unchanged.

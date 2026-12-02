#!/bin/sh
# Prepare ./config for docker compose: base Ender 3 V3 SE config + display sections.
set -eu
cd "$(dirname "$0")"
BASE=https://raw.githubusercontent.com/0xD34D/ender3-v3-se-klipper-config/main
mkdir -p config
if [ ! -f config/printer.cfg ]; then
    curl -fsSL "$BASE/printer-creality-ender3-v3-se-2023.cfg" -o config/printer.cfg
    curl -fsSL "$BASE/prtouch.cfg" -o config/prtouch.cfg
    sed -i 's|^serial:.*|serial: /dev/printer|' config/printer.cfg
    cat >> config/printer.cfg <<'CFG'

[include prtouch.cfg]

[e3v3se_display]
language: english

[save_variables]
filename: /opt/printer_data/config/variables.cfg

[virtual_sdcard]
path: /opt/printer_data/gcodes

[display_status]
[pause_resume]
[exclude_object]
CFG
    touch config/variables.cfg
fi
chmod -R a+rwX config
# printer device: PRINTER_SERIAL or the CH340 by-id path; without it the stack starts and waits
serial=${PRINTER_SERIAL:-$(ls /dev/serial/by-id/usb-1a86_USB_Serial* 2>/dev/null | head -1 || true)}
if [ -n "$serial" ]; then
    printf 'services:\n  klipper:\n    devices:\n      - %s:/dev/printer\n' "$serial" > docker-compose.override.yml
    echo "printer: $serial"
else
    rm -f docker-compose.override.yml
    echo "printer not found on USB: plug it in, then run ./setup.sh and docker compose up -d again"
fi
echo "config ready; start with: docker compose up -d"

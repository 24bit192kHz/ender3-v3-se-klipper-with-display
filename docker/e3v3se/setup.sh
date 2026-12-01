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
echo "config ready; start with: docker compose up -d"

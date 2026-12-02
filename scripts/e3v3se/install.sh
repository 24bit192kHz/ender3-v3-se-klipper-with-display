#!/bin/bash
# Klipper (this fork) + Moonraker + Fluidd for the Ender 3 V3 SE with its stock display.
#
#   curl -fsSL https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/install.sh -o install.sh
#   bash install.sh
#
# Debian 12/13, Raspberry Pi OS, Armbian, Ubuntu. Run as a normal user with sudo rights.
# An existing ~/klipper (KIAUH or manual install) is switched to this fork; Moonraker and Fluidd
# are installed only when missing. An existing printer.cfg is kept; only missing
# [e3v3se_display] / [save_variables] sections are added.
set -euo pipefail

REPO=${E3V3SE_REPO:-https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display}
BRANCH=${E3V3SE_BRANCH:-master}
BASE_CFG=https://raw.githubusercontent.com/0xD34D/ender3-v3-se-klipper-config/main
DATA=$HOME/printer_data
CFG=$DATA/config
KLIPPER=$HOME/klipper
ENV=$HOME/klippy-env

say() { printf '\n== %s\n' "$*"; }
[ "$(id -u)" -ne 0 ] || { echo "Run as a normal user with sudo rights, not root."; exit 1; }
sudo true

say "Packages"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl unzip nginx \
    python3-venv python3-dev libffi-dev build-essential >/dev/null
sudo usermod -aG dialout,tty "$USER"

say "Klipper ($REPO, $BRANCH)"
if [ -d "$KLIPPER/.git" ]; then
    git -C "$KLIPPER" remote set-url origin "$REPO"
    git -C "$KLIPPER" fetch -q origin "$BRANCH"
    git -C "$KLIPPER" checkout -q -B "$BRANCH" "origin/$BRANCH"
else
    git clone -q -b "$BRANCH" "$REPO" "$KLIPPER"
fi
[ -x "$ENV/bin/python" ] || python3 -m venv "$ENV"
"$ENV/bin/pip" install -q -U pip
"$ENV/bin/pip" install -q -r "$KLIPPER/scripts/klippy-requirements.txt"
"$ENV/bin/python" -c "import sys; sys.path.insert(0, '$KLIPPER/klippy'); import chelper; chelper.get_ffi()"
mkdir -p "$CFG" "$DATA/logs" "$DATA/gcodes" "$DATA/comms" "$DATA/systemd"
cat > "$DATA/systemd/klipper.env" <<EOF
KLIPPER_ARGS="$KLIPPER/klippy/klippy.py $CFG/printer.cfg -l $DATA/logs/klippy.log -I $DATA/comms/klippy.serial -a $DATA/comms/klippy.sock"
EOF
if [ ! -f /etc/systemd/system/klipper.service ]; then
    sudo tee /etc/systemd/system/klipper.service >/dev/null <<EOF
[Unit]
Description=Klipper 3D printer firmware
After=network-online.target
Wants=udev.target

[Service]
Type=simple
User=$USER
RemainAfterExit=yes
WorkingDirectory=$KLIPPER
EnvironmentFile=$DATA/systemd/klipper.env
ExecStart=$ENV/bin/python \$KLIPPER_ARGS
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable -q klipper
fi

say "Printer config"
if [ ! -f "$CFG/printer.cfg" ]; then
    curl -fsSL "$BASE_CFG/printer-creality-ender3-v3-se-2023.cfg" -o "$CFG/printer.cfg"
    curl -fsSL "$BASE_CFG/prtouch.cfg" -o "$CFG/prtouch.cfg"
    printf '\n[include prtouch.cfg]\n' >> "$CFG/printer.cfg"
    dev=$(ls /dev/serial/by-id/usb-1a86_USB_Serial* 2>/dev/null | head -1 || true)
    [ -n "$dev" ] && sed -i "s|^serial:.*|serial: $dev|" "$CFG/printer.cfg"
fi
grep -q '^\[e3v3se_display\]' "$CFG/printer.cfg" || printf '\n[e3v3se_display]\nlanguage: english\n' >> "$CFG/printer.cfg"
if ! grep -q '^\[save_variables\]' "$CFG"/*.cfg; then
    printf '\n[save_variables]\nfilename: %s/variables.cfg\n' "$CFG" >> "$CFG/printer.cfg"
    touch "$CFG/variables.cfg"
fi
grep -q '^\[exclude_object\]' "$CFG"/*.cfg || printf '\n[exclude_object]\n' >> "$CFG/printer.cfg"
grep -q '^\[virtual_sdcard\]' "$CFG"/*.cfg || printf '\n[virtual_sdcard]\npath: %s/gcodes\n' "$DATA" >> "$CFG/printer.cfg"
grep -q '^\[display_status\]' "$CFG"/*.cfg || printf '\n[display_status]\n' >> "$CFG/printer.cfg"
grep -q '^\[pause_resume\]' "$CFG"/*.cfg || printf '\n[pause_resume]\n' >> "$CFG/printer.cfg"

say "Moonraker"
if [ ! -d "$HOME/moonraker" ]; then
    git clone -q https://github.com/Arksine/moonraker.git "$HOME/moonraker"
    [ -f "$CFG/moonraker.conf" ] || cat > "$CFG/moonraker.conf" <<EOF
[server]
host: 0.0.0.0
port: 7125
klippy_uds_address: $DATA/comms/klippy.sock

[authorization]
trusted_clients:
    10.0.0.0/8
    127.0.0.0/8
    169.254.0.0/16
    172.16.0.0/12
    192.168.0.0/16
    FE80::/10
    ::1/128
cors_domains:
    *.lan
    *.local
    *://localhost
    *://localhost:*

[octoprint_compat]
[history]
[file_manager]
enable_object_processing: True

[update_manager]

[update_manager fluidd]
type: web
repo: fluidd-core/fluidd
path: ~/fluidd
EOF
    "$HOME/moonraker/scripts/install-moonraker.sh" -f -c "$CFG/moonraker.conf" -l "$DATA/logs/moonraker.log" -d "$DATA"
fi

say "Fluidd"
if [ -d "$HOME/mainsail" ] || ls /etc/nginx/sites-enabled/ 2>/dev/null | grep -q mainsail; then
    echo "Mainsail is installed: keeping it, Fluidd not added."
elif [ ! -f "$HOME/fluidd/index.html" ]; then
    mkdir -p "$HOME/fluidd"
    curl -fsSL https://github.com/fluidd-core/fluidd/releases/latest/download/fluidd.zip -o /tmp/fluidd.zip
    unzip -oq /tmp/fluidd.zip -d "$HOME/fluidd" && rm -f /tmp/fluidd.zip
    chmod o+x "$HOME"
    sudo tee /etc/nginx/sites-available/fluidd >/dev/null <<EOF
upstream apiserver { ip_hash; server 127.0.0.1:7125; }
map \$http_upgrade \$connection_upgrade { default upgrade; '' close; }
server {
    listen 80 default_server;
    access_log /var/log/nginx/fluidd-access.log;
    error_log /var/log/nginx/fluidd-error.log;
    gzip on; gzip_vary on; gzip_proxied any; gzip_comp_level 4; gzip_types text/plain text/css text/xml text/javascript application/javascript application/json application/xml;
    root $HOME/fluidd;
    index index.html;
    client_max_body_size 0;
    location / { try_files \$uri \$uri/ /index.html; }
    location = /index.html { add_header Cache-Control "no-store, no-cache, must-revalidate"; }
    location /websocket {
        proxy_pass http://apiserver/websocket;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection \$connection_upgrade;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_read_timeout 86400;
    }
    location ~ ^/(printer|api|access|machine|server)/ {
        proxy_pass http://apiserver\$request_uri;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Scheme \$scheme;
    }
}
EOF
    sudo rm -f /etc/nginx/sites-enabled/default
    sudo ln -sf /etc/nginx/sites-available/fluidd /etc/nginx/sites-enabled/fluidd
    sudo systemctl restart nginx
fi
say "Start"
sudo systemctl restart klipper
sudo systemctl restart moonraker 2>/dev/null || true
ip=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}' | head -1)
cat <<EOF

Done. Fluidd: http://$ip/
Next:
  1. Flash the board firmware (C13 or C14 .bin from the releases page) with a microSD card.
  2. Optional, for the redesigned UI: copy tjc-<language>.tft (e.g. tjc-ar.tft) from the releases page to
     ~/printer_data/config/ and run  DISPLAY_FLASH FILE=~/printer_data/config/tjc-ar.tft
     (about 18 minutes, printer idle), then add  custom_tft: True  and
     custom_tft_language: arabic (or the file's language) to [e3v3se_display].
EOF

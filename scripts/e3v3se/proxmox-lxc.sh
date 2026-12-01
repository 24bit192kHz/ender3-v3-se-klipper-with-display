#!/bin/bash
# Proxmox VE: create a Debian 13 LXC container with the printer's USB serial passed through and
# install Klipper (this fork) + Moonraker + Fluidd in it. Run on the Proxmox host as root:
#
#   bash -c "$(curl -fsSL https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/proxmox-lxc.sh)"
#
# Options (environment): CTID (next free id), STORAGE (local-lvm), BRIDGE (vmbr0), DISK (8 GB),
# MEMORY (1024 MB), CORES (2), HOSTNAME_CT (klipper), SERIAL (auto: the printer's CH340 by-id
# path; "none" = no passthrough), E3V3SE_REPO / E3V3SE_BRANCH (passed to install.sh).
set -euo pipefail
export LC_ALL=C.UTF-8 LANG=C.UTF-8

REPO_RAW=${E3V3SE_RAW:-https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master}
CTID=${CTID:-$(pvesh get /cluster/nextid)}
STORAGE=${STORAGE:-local-lvm}
BRIDGE=${BRIDGE:-vmbr0}
DISK=${DISK:-8}
MEMORY=${MEMORY:-1024}
CORES=${CORES:-2}
HOSTNAME=${HOSTNAME_CT:-klipper}
SERIAL=${SERIAL:-$(ls /dev/serial/by-id/usb-1a86_USB_Serial* 2>/dev/null | head -1 || true)}
[ "$SERIAL" = none ] && SERIAL=""
if [ -n "$SERIAL" ] && used=$(grep -l -- "$SERIAL" /etc/pve/lxc/*.conf 2>/dev/null) && [ -n "$used" ]; then
    echo "The printer port is already passed to another container ($used): not adding it."
    SERIAL=""
fi

command -v pct >/dev/null || { echo "Run this on a Proxmox VE host."; exit 1; }

pveam update >/dev/null
ARCH=$(dpkg --print-architecture)
TEMPLATE=$(pveam available --section system | awk -v a="_$ARCH.tar" '/debian-13-standard/ && index($2, a) {print $2}' | sort -V | tail -1)
[ -n "$TEMPLATE" ] || { echo "No Debian 13 template available."; exit 1; }
pveam list local | grep -q "$TEMPLATE" || pveam download local "$TEMPLATE"

echo "Creating CT $CTID ($HOSTNAME) on $STORAGE"
pct create "$CTID" "local:vztmpl/$TEMPLATE" \
    --hostname "$HOSTNAME" --cores "$CORES" --memory "$MEMORY" --swap 512 \
    --rootfs "$STORAGE:$DISK" --net0 "name=eth0,bridge=$BRIDGE,ip=dhcp" \
    --unprivileged 1 --features nesting=1 --onboot 1 --ostype debian
if [ -n "$SERIAL" ]; then
    pct set "$CTID" --dev0 "$SERIAL,gid=20,mode=0660"
    echo "Printer serial passed through: $SERIAL"
else
    echo "Printer not found on USB: add it later with  pct set $CTID --dev0 /dev/serial/by-id/<printer>,gid=20,mode=0660"
fi
pct start "$CTID"
for _ in $(seq 1 30); do pct exec "$CTID" -- getent hosts deb.debian.org >/dev/null 2>&1 && break; sleep 2; done

pct exec "$CTID" -- bash -c "
set -e
apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq sudo curl >/dev/null
id klipper >/dev/null 2>&1 || useradd -m -s /bin/bash -G dialout klipper
echo 'klipper ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/klipper && chmod 0440 /etc/sudoers.d/klipper
"
pct exec "$CTID" -- su - klipper -c "curl -fsSL $REPO_RAW/scripts/e3v3se/install.sh -o install.sh && \
    E3V3SE_REPO='${E3V3SE_REPO:-}' E3V3SE_BRANCH='${E3V3SE_BRANCH:-}' bash install.sh"

ip=$(pct exec "$CTID" -- hostname -I | awk '{print $1}')
echo
echo "CT $CTID ready. Fluidd: http://$ip/   Shell: pct enter $CTID  (user klipper)"

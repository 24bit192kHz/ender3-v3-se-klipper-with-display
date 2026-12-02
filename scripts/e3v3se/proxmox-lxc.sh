#!/bin/bash
# Proxmox VE host: Klipper in a Debian 13 LXC container with the printer's USB port, installed and
# updated by scripts/e3v3se/e3v3se inside it. Started by get.sh; running it again updates the container
# (found by its "e3v3se" tag) instead of creating another one.
#
# Options (environment): CTID (next free id), STORAGE (local-lvm), BRIDGE (vmbr0), DISK (8 GB),
# MEMORY (1024 MB), CORES (2), HOSTNAME_CT (klipper), plus the E3V3SE_* options of e3v3se.
set -uo pipefail
export LC_ALL=C.UTF-8

RAW=${E3V3SE_RAW:-https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master}
LINK_GLOB="/dev/serial/by-id/usb-1a86_USB_Serial*"
say() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
tty_ok() { [ -r /dev/tty ] && { : </dev/tty; } 2>/dev/null; }
ask() { local a=""; tty_ok && { printf '%s [%s]: ' "$1" "$2" >/dev/tty; read -r a </dev/tty; }; echo "${a:-$2}"; }
command -v pct >/dev/null || { echo "Run this on a Proxmox VE host."; exit 1; }

say "Printer on the host's USB"
while :; do
    SERIAL=$(ls $LINK_GLOB 2>/dev/null | head -1)
    [ -n "$SERIAL" ] && { echo "   $SERIAL"; break; }
    echo "   No printer on USB: switch it on and connect the USB-C port on its left side with a data cable."
    [ -n "${E3V3SE_NO_PRINTER:-}" ] && break
    tty_ok || break
    [ "$(ask 'Retry (r) or continue without the printer (s)?' r)" = s ] && break
done

CTID=${CTID:-$(grep -l '^tags:.*e3v3se' /etc/pve/lxc/*.conf 2>/dev/null | head -1 | xargs -r basename | cut -d. -f1)}
if [ -n "$CTID" ] && [ -f "/etc/pve/lxc/$CTID.conf" ]; then
    say "Updating container $CTID"
    pct status "$CTID" | grep -q running || pct start "$CTID"
else
    CTID=$(pvesh get /cluster/nextid)
    STORAGE=${STORAGE:-local-lvm}
    pveam update >/dev/null
    ARCH=$(dpkg --print-architecture)
    TEMPLATE=$(pveam available --section system | awk -v a="_$ARCH.tar" '/debian-13-standard/ && index($2, a) {print $2}' | sort -V | tail -1)
    [ -n "$TEMPLATE" ] || { echo "No Debian 13 template available."; exit 1; }
    pveam list local | grep -q "$TEMPLATE" || pveam download local "$TEMPLATE" >/dev/null
    say "Creating container $CTID (${HOSTNAME_CT:-klipper}) on $STORAGE"
    pct create "$CTID" "local:vztmpl/$TEMPLATE" --hostname "${HOSTNAME_CT:-klipper}" --tags e3v3se \
        --cores "${CORES:-2}" --memory "${MEMORY:-1024}" --swap 512 --rootfs "$STORAGE:${DISK:-8}" \
        --net0 "name=eth0,bridge=${BRIDGE:-vmbr0},ip=dhcp" --unprivileged 1 --features nesting=1 --onboot 1 \
        --ostype debian >/dev/null || exit 1
fi
if [ -n "$SERIAL" ] && ! grep -q "^dev[0-9]*: $SERIAL" "/etc/pve/lxc/$CTID.conf"; then
    if other=$(grep -l -- "$SERIAL" /etc/pve/lxc/*.conf 2>/dev/null) && [ -n "$other" ]; then
        echo "   The printer port is already given to another container ($other): not adding it."
    else
        pct set "$CTID" --dev0 "$SERIAL,gid=20,mode=0660" && echo "   printer port passed to the container"
        pct status "$CTID" | grep -q running && pct reboot "$CTID"
    fi
fi
pct status "$CTID" | grep -q running || pct start "$CTID"
for _ in $(seq 1 30); do pct exec "$CTID" -- getent hosts deb.debian.org >/dev/null 2>&1 && break; sleep 2; done

# The port is handed to the container as a fixed device node. Power cycles (firmware updates) can
# give the printer a new minor number: a udev-started unit re-creates the node in the container.
say "Port re-sync after printer power cycles"
mkdir -p /etc/e3v3se && echo "$CTID" > /etc/e3v3se/ctid
cat > /usr/local/sbin/e3v3se-serial-sync <<'EOF'
#!/bin/sh
# re-create the printer's device node in the Klipper container after the printer re-enumerates
CT=$(cat /etc/e3v3se/ctid 2>/dev/null) || exit 0
for LINK in /dev/serial/by-id/usb-1a86_USB_Serial*; do [ -e "$LINK" ] && break; done
i=0; while [ ! -e "$LINK" ] && [ $i -lt 20 ]; do sleep 0.5; i=$((i+1)); done
[ -e "$LINK" ] || exit 0
pct status "$CT" 2>/dev/null | grep -q running || exit 0
WANT=$(stat -L -c %t:%T "$LINK")
HAVE=$(pct exec "$CT" -- stat -c %t:%T "$LINK" 2>/dev/null </dev/null || echo none)
[ "$HAVE" = "$WANT" ] && exit 0
pct exec "$CT" -- sh -c "umount -l $LINK 2>/dev/null; rm -f $LINK; mkdir -p /dev/serial/by-id; mknod -m 660 $LINK c $((0x${WANT%:*})) $((0x${WANT#*:})) && chown 0:20 $LINK" </dev/null
logger -t e3v3se-serial-sync "CT $CT printer node $HAVE -> $WANT"
EOF
chmod 755 /usr/local/sbin/e3v3se-serial-sync
cat > /etc/systemd/system/e3v3se-serial-sync.service <<'EOF'
[Unit]
Description=Re-sync the printer's serial node into the Klipper container
[Service]
Type=oneshot
TimeoutStartSec=60
ExecStart=/usr/local/sbin/e3v3se-serial-sync
EOF
# no RUN+= (long-running work in udev stalls boot): udev only asks systemd to start the unit
cat > /etc/udev/rules.d/99-e3v3se-printer.rules <<'EOF'
ACTION=="add", SUBSYSTEM=="tty", KERNEL=="ttyUSB*", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", TAG+="systemd", ENV{SYSTEMD_WANTS}+="e3v3se-serial-sync.service"
EOF
systemctl daemon-reload; udevadm control --reload
echo "   installed (udev rule + e3v3se-serial-sync.service)"

E3V3SE_LANG=${E3V3SE_LANG:-}
if [ -z "$E3V3SE_LANG" ] && tty_ok && ! pct exec "$CTID" -- test -f /home/klipper/printer_data/config/variables.cfg 2>/dev/null; then
    E3V3SE_LANG=$(ask "Screen language besides English (ar zh de ru fr tr es it pt ja ko)" ar)
fi
say "Install inside container $CTID"
pct exec "$CTID" -- bash -c "
set -e
command -v sudo >/dev/null && command -v curl >/dev/null || { apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq sudo curl >/dev/null; }
id klipper >/dev/null 2>&1 || useradd -m -s /bin/bash -G dialout klipper
echo 'klipper ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/klipper && chmod 0440 /etc/sudoers.d/klipper
curl -fsSL '$RAW/scripts/e3v3se/e3v3se' -o /home/klipper/.e3v3se-run && chown klipper: /home/klipper/.e3v3se-run"
pct exec "$CTID" -- su - klipper -c "E3V3SE_LANG='$E3V3SE_LANG' E3V3SE_SCREEN='${E3V3SE_SCREEN:-}' \
    E3V3SE_FIRMWARE='${E3V3SE_FIRMWARE:-}' E3V3SE_NO_PRINTER='${E3V3SE_NO_PRINTER:-}' \
    E3V3SE_BRANCH='${E3V3SE_BRANCH:-}' E3V3SE_REPO='${E3V3SE_REPO:-}' E3V3SE_PRERELEASE='${E3V3SE_PRERELEASE:-}' bash ~/.e3v3se-run install"
rc=$?
ip=$(pct exec "$CTID" -- hostname -I | awk '{print $1}')
echo
echo "Container $CTID: Fluidd http://$ip/   Shell: pct enter $CTID (user klipper)   Update: run the same command again"
exit $rc

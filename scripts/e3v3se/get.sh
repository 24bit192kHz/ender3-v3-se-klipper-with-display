#!/bin/bash
# One-line installer and updater (Linux, Raspberry Pi, Proxmox):
#
#   curl -fsSL 24bit192khz.github.io/e3v3se|bash
#
# Debian/Ubuntu/Raspberry Pi OS/Armbian -> runs scripts/e3v3se/e3v3se here (as a normal user)
# Proxmox VE host                       -> Debian LXC container with the printer's USB port, same script inside
# Running it again updates the existing install. Windows: see get.ps1.
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true

BRANCH=${E3V3SE_BRANCH:-master}
RAW=${E3V3SE_RAW:-https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/$BRANCH}
SUPPORTED="Debian 12/13, Ubuntu 22.04+, Raspberry Pi OS, Armbian, Proxmox VE 8/9 and Windows 10/11"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

no() { printf 'Not supported: %s.\nSupported: %s.\nA Raspberry Pi (any model with 1 GB) with Raspberry Pi OS Lite is the simplest host.\n' "$1" "$SUPPORTED"; exit 1; }

[ "$(uname -s)" = Linux ] || no "$(uname -s)"
[ -e /proc/sys/fs/binfmt_misc/WSLInterop ] && ! command -v systemctl >/dev/null && no "WSL without systemd (use the Windows installer)"
pass=(E3V3SE_LANG="${E3V3SE_LANG:-}" E3V3SE_SCREEN="${E3V3SE_SCREEN:-}" E3V3SE_FIRMWARE="${E3V3SE_FIRMWARE:-}"
      E3V3SE_NO_PRINTER="${E3V3SE_NO_PRINTER:-}" E3V3SE_BRANCH="$BRANCH" E3V3SE_REPO="${E3V3SE_REPO:-}"
      E3V3SE_PRERELEASE="${E3V3SE_PRERELEASE:-}")

if command -v pveversion >/dev/null 2>&1; then
    [ "$(id -u)" -eq 0 ] || { echo "Run as root on the Proxmox host."; exit 1; }
    curl -fsSL "$RAW/scripts/e3v3se/proxmox-lxc.sh" -o "$TMP/proxmox-lxc.sh" || exit 1
    env "${pass[@]}" E3V3SE_RAW="$RAW" bash "$TMP/proxmox-lxc.sh"
    exit $?
fi

. /etc/os-release 2>/dev/null
case " ${ID:-} ${ID_LIKE:-} " in
*" debian "*|*" ubuntu "*|*" raspbian "*) ;;
*) no "${PRETTY_NAME:-this Linux distribution}" ;;
esac
curl -fsSL "$RAW/scripts/e3v3se/e3v3se" -o "$TMP/e3v3se" || { echo "Download failed: $RAW"; exit 1; }

if [ "$(id -u)" -eq 0 ]; then
    # root (fresh image, container): install for a dedicated user with sudo rights
    command -v sudo >/dev/null || { apt-get update -qq && apt-get install -y -qq sudo >/dev/null; }
    id klipper >/dev/null 2>&1 || useradd -m -s /bin/bash -G dialout klipper
    echo 'klipper ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/klipper && chmod 0440 /etc/sudoers.d/klipper
    install -o klipper -m 0755 "$TMP/e3v3se" /home/klipper/.e3v3se-run
    su - klipper -c "env $(printf '%q ' "${pass[@]}") bash ~/.e3v3se-run install"
    exit $?
fi
env "${pass[@]}" bash "$TMP/e3v3se" install

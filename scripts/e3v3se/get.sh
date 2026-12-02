#!/bin/bash
# One-line installer: Klipper (this fork) + Moonraker + Fluidd for the Ender 3 V3 SE display.
#
#   curl -fsSL https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/get.sh | bash
#
# Picks the method for this machine:
#   Proxmox VE host            -> new Debian LXC container with the printer passed through
#   Debian/Ubuntu/Raspberry Pi -> native install (systemd services, nginx)
#   any other Linux            -> Docker Compose (Docker is installed if missing)
# Force one with E3V3SE_METHOD=lxc|native|docker.
set -euo pipefail
export LC_ALL=C.UTF-8 LANG=C.UTF-8 2>/dev/null || true

REPO=${E3V3SE_REPO:-https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display}
BRANCH=${E3V3SE_BRANCH:-master}
RAW=${E3V3SE_RAW:-https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/$BRANCH}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

fetch() { curl -fsSL "$RAW/scripts/e3v3se/$1" -o "$TMP/$1"; }
host_ip() { ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}' | head -1; }
as_root() { if [ "$(id -u)" -eq 0 ]; then "$@"; else sudo "$@"; fi; }

case "$(uname -s)" in
    Linux) ;;
    Darwin) echo "macOS cannot pass the printer's USB port to Klipper. Use a Raspberry Pi or any Linux machine."; exit 1 ;;
    FreeBSD|OpenBSD|NetBSD|DragonFly)
        echo "Klipper's host software and Moonraker need Linux (Moonraker uses inotify). Install on a Linux machine,"
        echo "or run Debian in a VM (bhyve, vmm) with the printer's USB port passed through, then use this command there."
        exit 1 ;;
    *) echo "Unsupported system. On Windows run in PowerShell (as administrator):"
       echo "  irm $RAW/scripts/e3v3se/get.ps1 | iex"; exit 1 ;;
esac

method=${E3V3SE_METHOD:-}
if [ -z "$method" ]; then
    if command -v pveversion >/dev/null 2>&1; then method=lxc
    elif command -v apt-get >/dev/null 2>&1; then method=native
    else method=docker; fi
fi
echo "== Method: $method"

case "$method" in
lxc)
    [ "$(id -u)" -eq 0 ] || { echo "Run as root on the Proxmox host."; exit 1; }
    fetch proxmox-lxc.sh
    E3V3SE_RAW="$RAW" E3V3SE_REPO="$REPO" E3V3SE_BRANCH="$BRANCH" bash "$TMP/proxmox-lxc.sh"
    ;;
native)
    fetch install.sh
    if [ "$(id -u)" -eq 0 ]; then
        # root (fresh image or container): install for a dedicated user with sudo rights
        command -v sudo >/dev/null || { apt-get update -qq && apt-get install -y -qq sudo >/dev/null; }
        id klipper >/dev/null 2>&1 || useradd -m -s /bin/bash -G dialout klipper
        echo 'klipper ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/klipper && chmod 0440 /etc/sudoers.d/klipper
        install -o klipper -m 0644 "$TMP/install.sh" /home/klipper/install.sh
        su - klipper -c "E3V3SE_REPO='$REPO' E3V3SE_BRANCH='$BRANCH' bash install.sh"
    else
        E3V3SE_REPO="$REPO" E3V3SE_BRANCH="$BRANCH" bash "$TMP/install.sh"
    fi
    ;;
docker)
    if ! command -v docker >/dev/null 2>&1; then
        echo "== Installing Docker"
        if command -v pacman >/dev/null; then as_root pacman -Sy --noconfirm --needed docker docker-compose git
        elif command -v dnf >/dev/null; then
            # Fedora ships Docker; RHEL, Rocky, Alma need Docker's official repository
            as_root dnf install -y docker docker-compose git || {
                as_root dnf install -y dnf-plugins-core git
                as_root dnf config-manager --add-repo https://download.docker.com/linux/rhel/docker-ce.repo
                as_root dnf install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
            }
        elif command -v zypper >/dev/null; then as_root zypper -n install docker docker-compose git
        elif command -v apk >/dev/null; then as_root apk update && as_root apk add docker docker-cli-compose git && as_root rc-update add docker default
        else curl -fsSL https://get.docker.com | as_root sh; fi
        as_root systemctl enable --now docker 2>/dev/null || as_root rc-service docker start
    fi
    command -v git >/dev/null || { echo "Install git and run again."; exit 1; }
    DIR=${E3V3SE_DIR:-$HOME/e3v3se-klipper}
    if [ -d "$DIR/.git" ]; then git -C "$DIR" pull -q --ff-only; else git clone -q --depth 1 -b "$BRANCH" "$REPO" "$DIR"; fi
    cd "$DIR/docker/e3v3se"
    ./setup.sh
    printf 'FLUIDD_PORT=%s\nMOONRAKER_PORT=%s\n' "${FLUIDD_PORT:-80}" "${MOONRAKER_PORT:-7125}" > .env
    if docker info >/dev/null 2>&1; then docker compose up -d --build; else as_root docker compose up -d --build; fi
    echo "Done. Fluidd: http://$(host_ip):${FLUIDD_PORT:-80}/"
    ;;
*) echo "E3V3SE_METHOD must be lxc, native or docker"; exit 1 ;;
esac

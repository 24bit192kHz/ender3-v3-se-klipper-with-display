#!/bin/bash
# Moved: the installer is scripts/e3v3se/e3v3se (install, update, check). Kept for old links.
exec bash <(curl -fsSL https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/e3v3se) install "$@"

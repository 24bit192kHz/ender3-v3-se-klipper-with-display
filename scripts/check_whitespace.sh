#!/bin/bash
# Script to check whitespace in Klipper source code.

# Find SRCDIR from the pathname of this script
SRCDIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )"/.. && pwd )"
cd ${SRCDIR}

# Run whitespace tool on all source files
WS_DIRS="config/ docs/ klippy/ scripts/ src/ test/"
WS_EXCLUDE="-path scripts/kconfig -prune"
WS_FILES="-o -iname '*.[csh]' -o -name '*.py' -o -name '*.sh'"
WS_FILES="$WS_FILES -o -name '*.md' -o -name '*.cfg' -o -name '*.txt'"
WS_FILES="$WS_FILES -o -name '*.html' -o -name '*.css'"
WS_FILES="$WS_FILES -o -name '*.yaml' -o -name '*.yml'"
WS_FILES="$WS_FILES -o -name '*.css' -o -name '*.yaml' -o -name '*.yml'"
WS_FILES="$WS_FILES -o -name '*.test' -o -name '*.config'"
WS_FILES="$WS_FILES -o -iname '*.lds' -o -iname 'Makefile' -o -iname 'Kconfig'"
# Ender 3 V3 SE fork: Creality modules, the serial bridge, the display driver and their tools and
# tests follow their own style; Klipper's own sources stay checked
WS_SKIP='^(scripts/e3v3se|scripts/e3v3se_tft|scripts/e3v3se_site|test/e3v3se_display)/'
WS_SKIP="$WS_SKIP|^klippy/extras/(e3v3se_display|TJC3224|fl_more|rd_job|rd_layers|thumbrects|printerInterface|prtouch|hx711s|dirzctl|filter|serial_bridge)\\.py$"
WS_SKIP="$WS_SKIP|^src/(dirzctl|hx711s|serial_bridge)\\.c$|^src/stm32/serial_bridge\\.[ch]$|^src/generic/serial_bridge_irq\\.[ch]$"
eval find $WS_DIRS $WS_EXCLUDE $WS_FILES | grep -vE "$WS_SKIP" | xargs ./scripts/check_whitespace.py

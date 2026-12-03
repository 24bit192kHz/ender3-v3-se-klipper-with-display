#!/bin/sh
# Offline tests of the display driver against a pixel model of the panel (no printer needed).
# Custom-screen tests need the rendered pictures: E3V3SE_PICS=<dir> scripts/e3v3se_tft/build.py STOCK.tft
cd "$(dirname "$0")" || exit 1
fail=0
for t in baudcheck scen more_test morelist moreentry listcheck difftest leftover overflow remaintest; do
    out=$(python3 "$t.py" 2>&1 | tail -1)
    printf '%-10s %s\n' "$t" "$out"
    case "$out" in *Traceback*|*Error*|*FAIL*) fail=1;; esac
done
exit $fail

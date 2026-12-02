#!/bin/sh
# Render demo-<lang>.gif for every language into e3v3se_docs/images.
# usage: scripts/e3v3se_site/gifs.sh /path/to/stock/TJC_SET/tjc.tft [workdir]
set -e
STOCK=${1:?usage: gifs.sh STOCK_TJC.tft [workdir]}
W=${2:-${TMPDIR:-/tmp}/e3v3se-gifs}
cd "$(dirname "$0")/../.."
OUT=e3v3se_docs/images
for pair in ar:arabic zh:chinese de:german ru:russian fr:french tr:turkish es:spanish it:italian \
            pt:portuguese ja:japanese ko:korean; do
    l=${pair%%:*}; name=${pair#*:}
    [ -f "$W/pics_$l/pages/pages.json" ] ||
        E3V3SE_LANG=$l E3V3SE_PICS="$W/pics_$l" python3 scripts/e3v3se_tft/build.py "$STOCK" "$W/pics_$l/tjc.tft" >/dev/null
    E3V3SE_PICS="$W/pics_$l" E3_TFTLANG=$name python3 scripts/e3v3se_site/tour.py "$l" "$OUT/demo-$l.gif"
done
E3V3SE_PICS="$W/pics_ar" python3 scripts/e3v3se_site/tour.py en "$OUT/demo-en.gif"

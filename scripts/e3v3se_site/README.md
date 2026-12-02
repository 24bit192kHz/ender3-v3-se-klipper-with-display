# Website and demo GIFs

- `build_site.py OUT` turns `README.md` and every `README.<code>.md` into one page per language
  (`OUT/index.html`, `OUT/<code>/index.html`) with copy buttons and right-to-left layout for Arabic.
  The Pages workflow (`.github/workflows/static.yml`) runs it on every push that changes a README.
  Needs `python3-markdown`.
- `gifs.sh STOCK_TFT` renders `e3v3se_docs/images/demo-<code>.gif` for all languages. `tour.py` runs
  the real display driver against the pixel model in `test/e3v3se_display` with a fake printer, so
  the GIFs show exactly what the driver draws. Needs Pillow and the stock screen file (see
  `scripts/e3v3se_tft`).

A new README translation needs the language bar line at the top of every README and an entry in
`LANGS`, `COPY` and `COPIED` in `build_site.py`.

# More pages are entered WITHOUT a full-screen clear: flood the panel with a sentinel colour,
# enter each page, and require that every pixel was painted.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import difftest as DT
p, d, painter, rec = DT.build(False)
d.moon.http = lambda m, path, params=None: ({"enabled": True, "mode": "hyperlapse"} if "settings" in path else
    {"count": 3} if "frame" in path else {"jobs": [{"filename": "f%02d.gcode" % i, "status": "completed"} for i in range(3)]})
SENT = (1, 2, 3); bad = 0
def drain():
    p.reactor.run(0.5)
    for _ in range(800):
        if not d.lcd._txq and not d.lcd._bulk and not getattr(d.lcd, '_nbulk', None): break
        p.reactor.run(0.02)
for page in ("hub", "fans", "tuning", "mesh", "timelapse", "history", "console", "system"):
    for sel in (0, 3):
        d.Goto_MainMenu(); drain()
        painter.d.rectangle([0, 0, 239, 319], fill=SENT)
        d.Goto_More(page, sel=sel); drain()
        px = painter.img.load()
        pts = [(x, y) for y in range(320) for x in range(240) if px[x, y] == SENT]
        if pts:
            bad += 1
            xs = [a for a, _ in pts]; ys = [b for _, b in pts]
            print("UNPAINTED", page, "sel", sel, len(pts), "px box", (min(xs), min(ys), max(xs), max(ys)))
print("pages %d, with unpainted pixels %d" % (16, bad))

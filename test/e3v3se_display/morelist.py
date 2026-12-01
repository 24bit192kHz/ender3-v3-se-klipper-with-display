# More pages: after every knob step the incrementally-updated screen must equal a fresh full
# redraw of the same state (row seams, stale values, selection bar slivers).
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import difftest as DT
from PIL import ImageChops
p, d, painter, rec = DT.build(False)
d.moon.http = lambda m, path, params=None: ({"enabled": True, "mode": "hyperlapse"} if "settings" in path else
    {"count": 3} if "frame" in path else {"jobs": [{"filename": "f%02d.gcode" % i, "status": "completed"} for i in range(12)]})
def drain():
    p.reactor.run(0.3)
    for _ in range(800):
        if not d.lcd._txq and not d.lcd._bulk and not getattr(d.lcd, '_nbulk', None): break
        p.reactor.run(0.02)
bad = 0; steps = 0
for page in ("hub", "fans", "tuning", "mesh", "timelapse", "history", "system"):
    d.Goto_More(page); drain()
    rnd = random.Random(page)
    for i in range(60):
        k = rnd.choice(["down", "down", "up", "fast_down", "fast_up"])
        p.reactor.t += 1; d.key_event(k, p.reactor.t); drain(); steps += 1
        if d.checkkey != d.MorePage or d.mp_page != page or d.mp_edit:
            d.mp_edit = None; d.Goto_More(page); drain(); continue
        inc = painter.img.copy()
        sel, top = d.mp_sel, d.mp_top
        d.fl_clear(); d.mp_sel, d.mp_top = sel, top; d.mp_draw(full=True); drain()
        diff = ImageChops.difference(inc, painter.img).getbbox()
        if diff:
            bad += 1
            if bad <= 4: print("MISMATCH", page, i, k, "sel", sel, diff)
print("steps %d, mismatches %d" % (steps, bad))

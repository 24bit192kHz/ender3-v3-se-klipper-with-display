# Macros list: after every knob step the incrementally-updated screen must equal a fresh full
# redraw of the same state (catches selection-bar slivers on scrolls / fast jumps).
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import difftest as DT
from PIL import ImageChops
p, d, painter, rec = DT.build(False)
names = ['M%02d_' % i + 'X' * (i % 17) for i in range(35)]
d.printer.lookup_objects = lambda module=None: [('gcode_macro ' + n, None) for n in names] if module == 'gcode_macro' else []
def drain():
    p.reactor.run(0.3)
    for _ in range(800):
        if not d.lcd._txq and not d.lcd._bulk and not getattr(d.lcd, '_nbulk', None): break
        p.reactor.run(0.02)
d.Goto_Macros(); drain()
rnd = random.Random(7); bad = 0
for i in range(400):
    k = rnd.choice(['down', 'down', 'up', 'fast_down', 'fast_up'])
    p.reactor.t += 1; d.key_event(k, p.reactor.t); drain()
    inc = painter.img.copy()
    sel, top = d.mac_sel, d.mac_top
    d.fl_clear(); d.mac_sel, d.mac_top = sel, top; d.fl_macro_rows(full=True); drain()
    if ImageChops.difference(inc, painter.img).getbbox():
        bad += 1
        if bad <= 3: print('MISMATCH step', i, k, 'sel', sel, 'top', top, ImageChops.difference(inc, painter.img).getbbox())
print('steps 400, mismatches', bad)

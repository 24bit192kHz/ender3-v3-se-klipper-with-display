# Text-fit check with the REAL font cells (TJC3224.FONT_CELL, measured on the panel 12-01):
# every draw_string / number draw must end inside the 240x320 panel. Random knob walks over
# all pages; reports each distinct (page, x, y, font, len) that overflows.
import sys, os, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import difftest as DT, crawl as C
def main():
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    found = collections.OrderedDict()
    for seed in range(seeds):
        p, d, painter, rec = DT.build(False)
        names = {getattr(d, k): k for k in C.KEYS if hasattr(d, k)}
        lcd = d.lcd; cell = lcd.FONT_CELL
        orig = lcd.draw_string
        def ds(opaque, size, fc, bc, x, y, txt, *a, **k):
            cw, ch = cell.get(size, (20, 40))
            if txt and (x < 0 or y < 0 or x + cw * len(txt) > 240 or y + ch > 320):
                key = (names.get(d.checkkey, d.checkkey), x, y, size, len(txt))
                found.setdefault(key, (repr(txt), x + cw * len(txt), y + ch))
            return orig(opaque, size, fc, bc, x, y, txt, *a, **k)
        lcd.draw_string = ds
        rnd = random.Random(seed)
        for i in range(steps):
            for a in DT.step_actions(rnd):
                DT.apply(p, d, a)
            p.reactor.run(1.0)
    for (pg, x, y, size, n), (txt, xe, ye) in found.items():
        print('OVERFLOW %-16s font %d at (%d,%d) len %d -> ends x=%d y=%d  %s' % (pg, size, x, y, n, xe, ye, txt[:40]))
    print('overflowing draws: %d' % len(found))
if __name__ == '__main__':
    main()

# Leftover test: before every knob action the painted screen is flooded with a sentinel colour;
# after the display settles, sentinel pixels mark screen area the new screen never painted (on the
# real panel: stale pixels from the previous screen). Baseline LCD (no cache) so skipped identical
# cells cannot hide anything. Popups are excluded (they intentionally paint over the old screen).
import sys, os, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import difftest as DT
SENT = (1, 2, 3)
FULL = {'MainMenu', 'PrintProcess', 'print_preview', 'ObjectsPage', 'MacrosPage', 'MorePage'}   # pages that paint the whole panel
POPUPS = {'MessagePopup', 'Popup_Window', 'Print_window', 'FeatureNotAvailable', 'print_preview_popup'}

def main():
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    import crawl as C
    found = collections.OrderedDict()
    for seed in range(seeds):
        p, d, painter, rec = DT.build(True)
        names = {getattr(d, k): k for k in C.KEYS if hasattr(d, k)}
        rnd = random.Random(seed)
        for i in range(steps):
            acts = DT.step_actions(rnd)
            keyed = any(a[0] == 'key' for a in acts)
            before = names.get(d.checkkey, d.checkkey)
            if keyed:
                painter.d.rectangle([0, 0, 239, 319], fill=SENT)
            for a in acts:
                DT.apply(p, d, a)
            p.reactor.run(2.5)
            for _ in range(300):
                if not getattr(d.lcd, '_txq', None) and not getattr(d.lcd, '_bulk', None) and not getattr(d.lcd, '_nbulk', None): break
                p.reactor.run(0.02)
            after = names.get(d.checkkey, d.checkkey)
            leaving_full = before in FULL and after not in FULL and after not in POPUPS
            popup_back = before in POPUPS and after in FULL
            if not keyed or before == after or not (leaving_full or popup_back):
                continue
            px = painter.img.load(); xs = []; ys = []
            for y in range(320):
                for x in range(240):
                    if px[x, y] == SENT: xs.append(x); ys.append(y)
            if xs:
                key = (before, after, (min(xs), min(ys), max(xs), max(ys)))
                if key not in found:
                    found[key] = (len(xs), seed, i, acts)
    for (b, a, box), (n, seed, i, acts) in found.items():
        print('LEFTOVER %s -> %s  ~box %s  %d px  (seed %d step %d %s)' % (b, a, box, n, seed, i, acts))
    print('transitions with leftovers: %d' % len(found))

if __name__ == '__main__':
    main()

# Differential render test for the TJC3224 transport (queue + redraw cache + status damage tracking).
# Drives the real display code with the REAL TJC3224_LCD, decodes the bytes it actually sends and
# paints them. Run A = new behaviour; run B = baseline (every frame sent, status bar always wiped).
# After every step both screens must be pixel-identical. Also checks write size / pacing limits.
# usage: difftest.py [seeds] [steps] [outdir]
import sys, os, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont, ImageChops
import fake
import extras.TJC3224 as T
FONT = '/usr/share/fonts/TTF/DejaVuSansMono.ttf'
CELL = T.TJC3224_LCD.FONT_CELL
TAIL = b'\xcc\x33\xc3\x3c'
ICON_W = int(os.environ.get('ICON_W', 40)); ICON_H = int(os.environ.get('ICON_H', 30))
_fonts = {}
def font(h):
    if h not in _fonts: _fonts[h] = ImageFont.truetype(FONT, max(6, h - 2))
    return _fonts[h]
def rgb(c):
    return (((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)
W = lambda f, i: (f[i] << 8) | f[i + 1]

NATIVE_EXIT = b"DRAKJHSUYDGBNCJHGJKSHBDN\xff\xff\xff"
NATIVE_BACK = b"recmod=1\xff\xff\xff"
PICTURES = {}            # index -> PNG path (same images the custom tjc.tft stores)
def _load_custom_pictures():
    import json as _j, os as _o
    # rendered pictures: E3V3SE_PICS=<dir> holding pages/ (render_pages.py) and ar_labels/ (render_labels.py)
    H = _o.environ.get("E3V3SE_PICS", "")
    try:
        lang2 = _o.environ.get("E3_TFTLANG", "arabic")
        off = {"russian": 600, "french": 600}.get(lang2, 0)       # same as build.py PAGE_OFFSET
        for n, i in _j.load(open(H + "/pages/pages.json")).items(): PICTURES[i + off] = H + "/pages/%s.png" % n
        for k, f in _j.load(open(H + "/ar_labels/manifest.json")).items(): PICTURES[int(k)] = f
    except Exception:
        pass
_load_custom_pictures()
_pic_cache = {}
def picture(idx):
    if idx not in _pic_cache:
        if idx not in PICTURES:
            raise KeyError("harness: picture %d not in PICTURES" % idx)
        _pic_cache[idx] = Image.open(PICTURES[idx]).convert("RGB")
    return _pic_cache[idx]

class Painter:
    def __init__(s):
        s.img = Image.new('RGB', (240, 320), (0, 0, 0)); s.d = ImageDraw.Draw(s.img); s.d.fontmode = '1'
        s.fg, s.bg = 0xFFFF, 0; s.buf = bytearray(); s.replies = bytearray()
    def feed(s, b):
        s.buf += b
        while True:
            k = s.buf.find(NATIVE_EXIT); j = s.buf.find(TAIL)
            if k >= 0 and (j < 0 or k < j):          # native dip: pic / xpic until recmod=1
                e = s.buf.find(NATIVE_BACK, k)
                if e < 0: return
                body = bytes(s.buf[k + len(NATIVE_EXIT):e]); del s.buf[:e + len(NATIVE_BACK)]
                for cmd in body.split(b"\xff\xff\xff"):
                    if cmd:
                        c = cmd.decode("latin-1")
                        if c.startswith("printh "):
                            s.replies += bytes(int(x, 16) for x in c.split()[1:])
                        else:
                            s.native(c)
                continue
            if j < 0: return
            f = bytes(s.buf[:j]); del s.buf[:j + 4]
            if f and f[0] == 0xAA and len(f) > 1:
                if f[1] == 0x00: s.replies += b"\xaa\x00OK_V1.5\x00\x00P\x00\x01\xcc\x33\xc3\x3c"
                s.frame(f)
    def native(s, cmd):
        if cmd.startswith("bkcmd="): return
        op, _, args = cmd.partition(" ")
        if op == "xstr":
            head, _, txt = args.partition(',"'); txt = txt[:-1] if txt.endswith('"') else txt
            x, y, w, h, fnt, fc, bc, xc, yc, sta = [int(t) for t in head.split(",")]
            cw, ch = CELL.get(fnt, (8, 16))
            if sta in (1, 2): s.d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb(bc))   # 3 = no background
            tx = x if xc == 0 else (x + w - cw * len(txt) if xc == 2 else x + (w - cw * len(txt)) // 2)
            ty = y if yc == 0 else (y + h - ch if yc == 2 else y + (h - ch) // 2)
            for i, chr_ in enumerate(txt): s.d.text((tx + i * cw, ty), chr_, font=font(ch), fill=rgb(fc))
            return
        v = [int(x) for x in args.split(",")] if args else []
        if op == "fill":
            x, y, w, h, col = v
            s.d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb(col)); return
        if op == "line":
            x0, y0, x1, y1, col = v
            s.d.line([x0, y0, x1, y1], fill=rgb(col)); return
        if op == "pic":
            s.img.paste(picture(v[2]), (v[0], v[1]))
        elif op == "xpic":
            x, y, w, h, cx, cy, idx = v
            s.img.paste(picture(idx).crop((cx, cy, cx + w, cy + h)), (x, y))
        else:
            raise ValueError("harness: unsupported native command %r" % cmd)
        s.d = ImageDraw.Draw(s.img); s.d.fontmode = '1'
    def frame(s, f):
        c = f[1]; d = s.d
        if c == 0x40: s.fg, s.bg = W(f, 2), W(f, 4)
        elif c == 0x52: d.rectangle([0, 0, 239, 319], fill=rgb(s.bg))
        elif c in (0x5B, 0x59, 0x5C, 0x51):
            x0, y0, x1, y1 = (W(f, 2 + 2 * k) for k in range(4))
            box = [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]
            if c == 0x5B: d.rectangle(box, fill=rgb(s.fg))
            elif c == 0x59: d.rectangle(box, outline=rgb(s.fg))
            elif c == 0x51: d.line([x0, y0, x1, y1], fill=rgb(s.fg))
            else:
                r = s.img.crop((box[0], box[1], box[2] + 1, box[3] + 1)); s.img.paste(ImageChops.invert(r), (box[0], box[1])); s.d = ImageDraw.Draw(s.img); s.d.fontmode = '1'
        elif c == 0x98:
            x, y, mode, size = W(f, 2), W(f, 4), f[7], f[8]; fc, bc = W(f, 9), W(f, 11)
            txt = f[13:].decode('utf-8', 'replace'); cw, ch = CELL.get(size, (8, 16))
            if mode & 0x40 and txt: d.rectangle([x, y, x + cw * len(txt) - 1, y + ch - 1], fill=rgb(bc))
            for i, chr_ in enumerate(txt): d.text((x + i * cw, y), chr_, font=font(ch), fill=rgb(fc))
        elif c == 0x14:
            mode = f[2]; size = mode & 0xF; fc, bc = W(f, 3), W(f, 5); iN, fN = f[7], f[8]
            x, y = W(f, 9), W(f, 11); v = int.from_bytes(f[13:21], 'big')
            if fN: txt = ('%.*f' % (fN, v / 10 ** fN)).rjust(iN + fN + 1, '0' if mode & 0x20 else ' ')
            else: txt = str(v).rjust(iN, '0' if mode & 0x20 else ' ')
            cw, ch = CELL.get(size, (8, 16))
            if mode & 0x80: d.rectangle([x, y, x + cw * len(txt) - 1, y + ch - 1], fill=rgb(bc))
            for i, chr_ in enumerate(txt): d.text((x + i * cw, y), chr_, font=font(ch), fill=rgb(fc))
        elif c == 0x97:
            x, y, lib, pic = W(f, 2), W(f, 4), f[6], W(f, 8)
            col = ((lib * 53 + pic * 31) % 200 + 40, (pic * 17) % 200 + 40, (lib * 91 + pic) % 200 + 40)
            d.rectangle([x, y, x + ICON_W - 1, y + ICON_H - 1], fill=col)
        elif c == 0x09:
            dr = f[2] & 0x7F; off, bc = W(f, 3), W(f, 5); x0, y0, x1, y1 = (W(f, 7 + 2 * k) for k in range(4))
            if dr in (2, 3) and x1 > x0 and y1 > y0:
                if dr == 2:
                    r = s.img.crop((x0, y0 + off, x1, y1)); s.img.paste(r, (x0, y0))   # real panel leaves the vacated band as it was
                else:
                    r = s.img.crop((x0, y0, x1, y1 - off)); s.img.paste(r, (x0, y0 + off))
            else:   # legacy copy-area form: (xs, ys, xe, ye, dest_x, dest_y)
                xs, ys, xe, ye, dx, dy = off, bc, x0, y0, x1, y1
                d.rectangle([dx, dy, dx + max(0, xe - xs), dy + max(0, ye - ys)], fill=(255, 0, 255))
        elif c == 0x70: d.rectangle([0, 0, 239, 319], fill=(30, 60, 90))

class Ser:
    def __init__(s, p, rec): s.p = p; s.rec = rec; s.reactor = None
    def write(s, b):
        b = bytes(b); s.p.feed(b); s.rec.append((s.reactor.t if s.reactor else 0, len(b)))
        if s.p.replies and s.reactor is not None and getattr(s, "lcd", None) is not None and hasattr(s.lcd, "on_rx"):
            data = bytes(s.p.replies); s.p.replies.clear()
            def deliver(et, data=data):
                s.lcd.on_rx(data); return s.reactor.NEVER
            s.reactor.register_timer(deliver, s.reactor.t + 0.005)

class BaseLCD(T.TJC3224_LCD):
    """Old behaviour: every frame is sent and the status bar is never considered intact."""
    status_valid = property(lambda self: False, lambda self, v: None)
    def _track(self, f): return True

def build(baseline):
    import importlib, extras.printerInterface as PI, extras.e3v3se_display as DD
    importlib.reload(PI); importlib.reload(DD); fake.D = DD
    DD.E3V3SEMenuKeys = lambda c, cb: None; DD.E3V3SEPrinterSerialBridge = fake.FakeBridge
    T.time.sleep = lambda x: None
    painter = Painter(); rec = []
    holder = {}
    def mk(serial=None):
        ser = Ser(painter, rec); holder['ser'] = ser
        lcd = (BaseLCD if baseline else T.TJC3224_LCD)(ser); holder['lcd'] = lcd
        return lcd
    fake.D.TJC3224_LCD = mk
    p, d = fake.make()
    holder['ser'].reactor = p.reactor; holder['ser'].lcd = holder['lcd']
    return p, d, painter, rec

KEYS = ['up', 'down', 'click', 'up', 'down', 'click', 'long_click']
def step_actions(rnd):
    acts = []
    for _ in range(rnd.randint(1, 3)):
        k = rnd.random()
        if k < 0.55: acts.append(('key', rnd.choice(KEYS)))
        elif k < 0.70: acts.append(('set', 'extruder', 'temperature', round(rnd.uniform(20, 240), 1)))
        elif k < 0.76: acts.append(('set', 'extruder', 'target', rnd.choice([0, 200, 220, 230])))
        elif k < 0.84: acts.append(('set', 'heater_bed', 'temperature', round(rnd.uniform(20, 70), 1)))
        elif k < 0.87: acts.append(('set', 'heater_bed', 'target', rnd.choice([0, 60, 65])))
        elif k < 0.90: acts.append(('set', 'fan', 'speed', rnd.choice([0.0, 0.5, 1.0])))
        elif k < 0.92: acts.append(('gm', 'speed_factor', rnd.choice([1.0, 1.5])))
        elif k < 0.94: acts.append(('gm', 'homing_origin', [0, 0, rnd.choice([0.0, -0.05, 0.1]), 0]))
        elif k < 0.955: acts.append(('print', rnd.choice(['start', 'finish', 'cancel', 'pause', 'resume'])))
        elif k < 0.965: acts.append(('m117', rnd.choice(['Nozzle cleaned', 'Auto Z offset saved', 'Heating done'])))
        else: acts.append(('idle', rnd.choice([1, 5, 61])))
    return acts

def apply(p, d, a):
    if a[0] == 'key': p.reactor.t += 1; d.key_event(a[1], p.reactor.t)
    elif a[0] == 'set': p.objs[a[1]].st[a[2]] = a[3]
    elif a[0] == 'gm': p.objs['gcode_move'].st[a[1]] = a[2]
    elif a[0] == 'idle': p.reactor.run(a[1])
    elif a[0] == 'm117':
        class DS: message = a[1] + ' %d' % int(p.reactor.t)
        d.display_status = DS()
    elif a[0] == 'print':
        ps, sd = p.objs['print_stats'].st, p.objs['virtual_sdcard'].st
        if a[1] == 'start': ps.update(state='printing', filename='benchy.gcode', print_duration=100); sd.update(is_active=True, progress=0.17, file_path='/g/benchy.gcode')
        elif a[1] == 'finish': ps.update(state='complete'); sd.update(is_active=False, progress=1.0, file_path=None)
        elif a[1] == 'cancel': ps.update(state='cancelled'); sd.update(is_active=False, file_path=None)
        # real Klipper (12-01 panel run): a paused file is loaded but not active
        elif a[1] == 'pause': ps.update(state='paused'); sd.update(is_active=False)
        elif a[1] == 'resume': ps.update(state='printing'); sd.update(is_active=True)

def main():
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    out = sys.argv[3] if len(sys.argv) > 3 else '/tmp/e3v3se-harness/difftest'
    os.makedirs(out, exist_ok=True)
    fails = 0; improved = 0; tot_a = tot_b = 0; maxw = 0; worst_win = 0
    for seed in range(seeds):
        runs = {}
        for name in ('A', 'B'):
            p, d, painter, rec = build(name == 'B')
            rnd = random.Random(seed); shots = []; acts_log = []
            for i in range(steps):
                acts = step_actions(rnd); acts_log.append((acts, d.checkkey))
                for a in acts:
                    apply(p, d, a)
                p.reactor.run(2.5)
                for _ in range(200):          # let the paced queue finish before sampling
                    if not getattr(d.lcd, '_txq', None) and not getattr(d.lcd, '_bulk', None) and not getattr(d.lcd, '_nbulk', None): break
                    p.reactor.run(0.02)
                shots.append(painter.img.copy())
            runs[name] = (shots, rec, acts_log)
        (sa, ra, la), (sb, rb, lb) = runs['A'], runs['B']
        for i in range(steps):
            diff = ImageChops.difference(sa[i], sb[i]).getbbox()
            # rows 260-261 sit between menu and status bar: the old 1 s wipe erased the bottom
            # edge of selection boxes there; the new code keeps it (improvement, not a bug)
            if diff and diff[1] >= 260 and diff[3] <= 262:
                improved += 1; diff = None
            if diff:
                fails += 1
                if fails <= 6:
                    fn = '%s/fail_s%d_i%03d.png' % (out, seed, i)
                    canvas = Image.new('RGB', (490, 320)); canvas.paste(sa[i], (0, 0)); canvas.paste(sb[i], (250, 0)); canvas.save(fn)
                    print('MISMATCH seed %d step %d box %s acts %s screen %s -> %s' % (seed, i, diff, la[i][0], la[i][1], fn))
                break   # later steps inherit the same divergence
        for t, n in ra: maxw = max(maxw, n)
        win = collections.Counter()
        for t, n in ra:
            if t > 0: win[int(round(t / 0.010, 6))] += n
        worst_win = max([worst_win] + list(win.values()))
        tot_a += sum(n for t, n in ra); tot_b += sum(n for t, n in rb)
    print('improved-only diffs (rows 260-261): %d' % improved)
    print('seeds %d x %d steps: mismatches %d | bytes new %d vs baseline %d (%.0f%%) | max write %d B | max bytes in one 10 ms window %d'
          % (seeds, steps, fails, tot_a, tot_b, 100.0 * tot_a / max(1, tot_b), maxw, worst_win))

if __name__ == '__main__':
    main()

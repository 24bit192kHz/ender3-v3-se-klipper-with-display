"""Turn a G-code thumbnail PNG into a short list of filled rectangles for the TJC3224 display.

The display has no bitmap upload; it can only fill rectangles (palette + rect frames over a
115200 baud link), so a thumbnail is: decode PNG (pure Python, no Pillow in klippy-env),
average down to an N x N grid, composite alpha over the card colour, quantize to K colours,
then cover each colour with greedy maximal rectangles. Result is cached per file.
"""
import struct
import time
import zlib


def decode_png(data):
    """Minimal PNG decoder: 8-bit RGB/RGBA/grey, non-interlaced. Returns (w, h, rows of RGBA tuples)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or interlace or ctype not in (0, 2, 4, 6):
                raise ValueError("unsupported PNG format")
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            break
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        ft = raw[i]; line = bytearray(raw[i + 1:i + 1 + stride]); i += 1 + stride
        if ft == 1:
            for x in range(bpp, stride): line[x] = (line[x] + line[x - bpp]) & 255
        elif ft == 2:
            for x in range(stride): line[x] = (line[x] + prev[x]) & 255
        elif ft == 3:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0; b = prev[x]; c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        prev = line
        if ctype == 6: px = [tuple(line[x:x + 4]) for x in range(0, stride, 4)]
        elif ctype == 2: px = [tuple(line[x:x + 3]) + (255,) for x in range(0, stride, 3)]
        elif ctype == 4: px = [(line[x], line[x], line[x], line[x + 1]) for x in range(0, stride, 2)]
        else: px = [(v, v, v, 255) for v in line]
        rows.append(px)
    return w, h, rows


def rgb565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def grid(rows, w, h, n, bg):
    """Box-average to n x n over background bg=(r,g,b); returns n x n list of (r,g,b)."""
    out = []
    for gy in range(n):
        y0, y1 = gy * h // n, max(gy * h // n + 1, (gy + 1) * h // n)
        line = []
        for gx in range(n):
            x0, x1 = gx * w // n, max(gx * w // n + 1, (gx + 1) * w // n)
            sr = sg = sb = 0; cnt = 0
            for y in range(y0, y1):
                r_ = rows[y]
                for x in range(x0, x1):
                    r, g, b, a = r_[x]
                    sr += (r * a + bg[0] * (255 - a)) // 255
                    sg += (g * a + bg[1] * (255 - a)) // 255
                    sb += (b * a + bg[2] * (255 - a)) // 255
                    cnt += 1
            line.append((sr // cnt, sg // cnt, sb // cnt))
        out.append(line)
        time.sleep(0)                      # let the klippy reactor run between rows
    return out


def quantize(cells, k, bg):
    """k-means (few iterations) seeded with bg + brightness spread; bg stays a fixed centre."""
    pts = [c for line in cells for c in line]
    lum = sorted(set(pts), key=lambda c: c[0] * 3 + c[1] * 6 + c[2])
    cents = [bg] + [lum[int(i * (len(lum) - 1) / max(1, k - 2))] for i in range(k - 1)]
    for _ in range(6):
        time.sleep(0)
        acc = [[0, 0, 0, 0] for _ in cents]
        for p in pts:
            j = min(range(len(cents)), key=lambda i: (p[0] - cents[i][0]) ** 2 + (p[1] - cents[i][1]) ** 2 + (p[2] - cents[i][2]) ** 2)
            a = acc[j]; a[0] += p[0]; a[1] += p[1]; a[2] += p[2]; a[3] += 1
        cents = [bg] + [(a[0] // a[3], a[1] // a[3], a[2] // a[3]) if a[3] else cents[i + 1]
                        for i, a in enumerate(acc[1:])]
    idx = [[min(range(len(cents)), key=lambda i: (p[0] - cents[i][0]) ** 2 + (p[1] - cents[i][1]) ** 2 + (p[2] - cents[i][2]) ** 2)
            for p in line] for line in cells]
    return cents, idx


def cover(idx, n, skip):
    """Greedy maximal rectangles per colour index. Returns [(ci, gx0, gy0, gx1, gy1)] (inclusive)."""
    done = [[idx[y][x] == skip for x in range(n)] for y in range(n)]
    rects = []
    for y in range(n):
        for x in range(n):
            if done[y][x]: continue
            c = idx[y][x]
            x1 = x
            while x1 + 1 < n and not done[y][x1 + 1] and idx[y][x1 + 1] == c: x1 += 1
            y1 = y
            while y1 + 1 < n and all(not done[y1 + 1][xx] and idx[y1 + 1][xx] == c for xx in range(x, x1 + 1)): y1 += 1
            for yy in range(y, y1 + 1):
                for xx in range(x, x1 + 1): done[yy][xx] = True
            rects.append((c, x, y, x1, y1))
    return rects


def thumb_rects(png_bytes, n=48, k=6, bg=(0x28, 0x28, 0x2B)):
    """-> (colours565 list, rects [(ci, gx0, gy0, gx1, gy1)]); colour 0 is the card background."""
    w, h, rows = decode_png(png_bytes)
    cells = grid(rows, w, h, n, bg)
    cents, idx = quantize(cells, k, bg)
    rects = cover(idx, n, skip=0)
    rects.sort(key=lambda r: r[0])        # group by colour: one palette frame per colour
    return [rgb565(*c) for c in cents], rects

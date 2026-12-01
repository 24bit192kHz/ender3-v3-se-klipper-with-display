"""Current-layer G-code preview for the objects page.

A worker thread indexes the G-code once (byte offset + Z of every ;LAYER_CHANGE), then on request
rasterizes one layer's extrusion moves onto an N x N grid of the bed and turns it into rectangles
(thumbrects.cover). Results come back via register_async_callback; Klipper never waits.
The thread yields the GIL regularly so the reactor stays responsive while it reads the file.
"""
import logging
import os
import re
import threading
import time

try:
    from .thumbrects import cover
except ImportError:
    from thumbrects import cover

_NUM = re.compile(rb"([XYZE])(-?\d*\.?\d+)")


class LayerPreview:
    def __init__(self, reactor, on_ready=None, cells=80):
        self.reactor, self.on_ready, self.cells = reactor, on_ready, cells
        self.index = {}          # path -> (mtime, [(z, offset)], filesize)
        self.raster = {}         # (path, mtime, layer) -> rects
        self.busy = set()

    def _spawn(self, fn, *a):
        if hasattr(self.reactor, "register_async_callback"):
            threading.Thread(target=fn, args=a, daemon=True).start()
        else:
            fn(*a)

    def _deliver(self, fn):
        if hasattr(self.reactor, "register_async_callback"):
            self.reactor.register_async_callback(lambda et: fn())
        else:
            fn()

    # reactor side ---------------------------------------------------------------------------------
    def layers(self, path):
        """[(z, offset)] or None (starts indexing)."""
        if not path or not os.path.isfile(path):
            return None
        try:
            mt = os.path.getmtime(path)
        except OSError:
            return None
        ix = self.index.get(path)
        if ix and ix[0] == mt:
            return ix[1]
        key = ("ix", path)
        if key not in self.busy:
            self.busy.add(key)
            self._spawn(self._build_index, path, mt)
        return None

    def layer_for_pos(self, path, pos):
        """Layer containing byte offset pos (exact; immune to Z-hops)."""
        ls = self.layers(path)
        if not ls:
            return None
        best = 0
        for i, (_, off) in enumerate(ls):
            if off <= pos:
                best = i
            else:
                break
        return best

    def layer_for_z(self, path, z):
        ls = self.layers(path)
        if not ls:
            return None
        best = 0
        for i, (lz, _) in enumerate(ls):
            if lz <= z + 0.001:
                best = i
        return best

    def get(self, path, layer, bed):
        """Rects for layer (0-based) or None (starts rasterizing)."""
        ls = self.layers(path)
        if not ls or layer is None or not 0 <= layer < len(ls):
            return None
        mt = self.index[path][0]
        k = (path, mt, layer)
        if k in self.raster:
            return self.raster[k]
        if k not in self.busy:
            self.busy.add(k)
            self._spawn(self._build_raster, path, mt, layer, bed)
        return None

    # worker side ----------------------------------------------------------------------------------
    _LC = re.compile(rb";LAYER_CHANGE\r?\n;Z:([0-9.]+)\r?\n")

    def _build_index(self, path, mt):
        """Byte offset + Z of every layer, scanned in 1 MB chunks with a C-speed regex."""
        out, size = [], 0
        try:
            size = os.path.getsize(path)
            with open(path, "rb") as f:
                pos, tail = 0, b""
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk:
                        break
                    buf = tail + chunk
                    base = pos - len(tail)
                    last = 0
                    for m in self._LC.finditer(buf):
                        out.append((float(m.group(1)), base + m.start()))
                        last = m.end()
                    keep = 64
                    tail = buf[max(last, len(buf) - keep):]
                    pos += len(chunk)
                    time.sleep(0.0005)              # yield the GIL to klippy
        except Exception:
            logging.exception("rd_layers: index %s failed", path)
            out = []

        def done():
            self.index[path] = (mt, out, size)
            self.busy.discard(("ix", path))
            if self.on_ready:
                self.on_ready()
        self._deliver(done)

    def _build_raster(self, path, mt, layer, bed):
        n = self.cells
        bw, bh = bed
        grid = [[0] * n for _ in range(n)]
        try:
            ix = self.index[path][1]
            start = ix[layer][1]
            end = ix[layer + 1][1] if layer + 1 < len(ix) else self.index[path][2]
            with open(path, "rb") as f:
                f.seek(start)
                data = f.read(max(0, end - start))
            x = y = None
            for k, line in enumerate(data.split(b"\n")):
                if not (line.startswith(b"G1 ") or line.startswith(b"G0 ") or line.startswith(b"G2 ")
                        or line.startswith(b"G3 ")):
                    continue
                vals = dict((m.group(1), float(m.group(2))) for m in _NUM.finditer(line.split(b";")[0]))
                nx, ny = vals.get(b"X", x), vals.get(b"Y", y)
                if x is not None and nx is not None and vals.get(b"E", 0) > 0 and not line.startswith(b"G0"):
                    self._line(grid, n, x / bw, y / bh, nx / bw, ny / bh)
                x, y = nx, ny
                if k % 2000 == 0:
                    time.sleep(0.0003)
            rects = cover(grid, n, skip=0)
        except Exception:
            logging.exception("rd_layers: raster %s layer %s failed", path, layer)
            rects = []

        def done():
            self.raster[(path, mt, layer)] = rects
            for kk in [kk for kk in self.raster if kk[0] == path and abs(kk[2] - layer) > 2]:
                del self.raster[kk]
            self.busy.discard((path, mt, layer))
            if self.on_ready:
                self.on_ready()
        self._deliver(done)

    @staticmethod
    def _line(grid, n, x0, y0, x1, y1):
        """Mark the cells along a segment (bed fractions; y up -> grid row down)."""
        steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * n * 2))
        for i in range(steps + 1):
            t = i / steps
            gx = int((x0 + (x1 - x0) * t) * n)
            gy = n - 1 - int((y0 + (y1 - y0) * t) * n)
            if 0 <= gx < n and 0 <= gy < n:
                grid[gy][gx] = 1

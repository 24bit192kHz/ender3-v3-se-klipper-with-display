"""Job info for the redesigned screens: Moonraker metadata + thumbnail rectangles.

Everything slow (HTTP to Moonraker, reading/decoding the PNG, building rectangles) runs in a
worker thread; results come back to the klippy reactor through register_async_callback, so the
display never blocks Klipper. Results are cached per file (keyed by name + modified time).
"""
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request

try:
    from .thumbrects import thumb_rects
except ImportError:  # harness / standalone
    from thumbrects import thumb_rects

MOONRAKER = "http://127.0.0.1:7125"


class JobInfo:
    def __init__(self, reactor, gcode_dir_fn, on_ready=None, thumb_cells=48, thumb_colors=8,
                 card_rgb=(0x28, 0x28, 0x2B)):
        self.reactor = reactor
        self.gcode_dir_fn = gcode_dir_fn          # -> absolute gcodes dir (virtual_sdcard)
        self.on_ready = on_ready                  # called in reactor context with filename
        self.cells, self.colors, self.card_rgb = thumb_cells, thumb_colors, card_rgb
        self.cache = {}                           # filename -> dict
        self.pending = set()
        self.lock = threading.Lock()
        self.fetch_metadata = self._moonraker_metadata
        self.fetch_last_job = self._moonraker_last_job
        self.last_job = None
        self.last_job_t = 0.0

    # ---- public (reactor thread) -------------------------------------------------------
    RETRY_S = 30.0

    def _mtime(self, filename):
        try:
            return os.path.getmtime(os.path.join(self.gcode_dir_fn(), filename))
        except OSError:
            return None

    def get(self, filename):
        """Cached info dict or None (and starts a fetch). A re-sliced file (new mtime) or a
        failed fetch older than RETRY_S is fetched again; the stale entry is still returned
        meanwhile so the screen never goes blank."""
        if not filename:
            return None
        info = self.cache.get(filename)
        if info is None:
            self.request(filename)
        elif info.get("mtime") != self._mtime(filename) or (
                not info.get("ok") and time.time() - info.get("t", 0) > self.RETRY_S):
            self.request(filename, force=True)
        return info

    def request(self, filename, force=False):
        if not filename or (filename in self.pending) or (filename in self.cache and not force):
            return
        self.pending.add(filename)
        self._spawn(self._work, filename)

    def request_last_job(self):
        self.last_job_t = time.time()
        self._spawn(self._work_last_job)

    def last_job_stale(self, max_age=30.0):
        """True when the history may have changed since the last fetch (a deleted or new job
        must reach the home card; the card kept showing a job deleted in Fluidd)."""
        return self.last_job is None or time.time() - self.last_job_t > max_age

    # ---- worker ---------------------------------------------------------------------------
    def _spawn(self, fn, *args):
        if hasattr(self.reactor, "register_async_callback"):
            t = threading.Thread(target=fn, args=args, daemon=True)
            t.start()
        else:                                     # test harness: run inline
            fn(*args)

    def _deliver(self, fn):
        if hasattr(self.reactor, "register_async_callback"):
            self.reactor.register_async_callback(lambda et: fn())
        else:
            fn()

    def _work(self, filename):
        info = {"filename": filename, "mtime": self._mtime(filename), "t": time.time(), "ok": False}
        try:
            md = self.fetch_metadata(filename) or {}
            info["meta"] = md
            thumb = self._pick_thumb(md, filename)
            if thumb:
                with open(thumb, "rb") as f:
                    data = f.read()
                # several resolutions: each screen slot takes the finest one within its link
                # budget (a busy image at 48 cells is ~700 rectangles = 2.4 s on the wire)
                info["thumbs"] = {}
                for n in (48, 32, 24, 16):
                    cols, rects = thumb_rects(data, n, self.colors, self.card_rgb)
                    info["thumbs"][n] = (n, cols, rects)
                    time.sleep(0.001)               # yield the GIL to klippy
                info["thumb"] = info["thumbs"][48]
            info["ok"] = bool(md)
        except Exception:
            logging.exception("rd_job: info for %s failed", filename)

        def done():
            self.cache[filename] = info
            while len(self.cache) > 24:          # keep memory bounded (oldest first)
                self.cache.pop(next(iter(self.cache)))
            self.pending.discard(filename)
            if self.on_ready:
                self.on_ready(filename)
        self._deliver(done)

    def _work_last_job(self):
        try:
            job = self.fetch_last_job()
        except Exception:
            job = None

        def done():
            old = self.last_job
            self.last_job = job
            if job and job.get("filename"):
                self.request(job["filename"])
            def sig(j):
                j = j or {}
                return (j.get("job_id"), j.get("filename"), j.get("status"))
            if self.on_ready and (old is None or sig(old) != sig(job)):
                self.on_ready(None)
        self._deliver(done)

    def _pick_thumb(self, md, filename):
        base = self.gcode_dir_fn()
        best = None
        for t in md.get("thumbnails") or []:
            w = t.get("width", 0)
            if 64 <= w <= 128 and (best is None or abs(w - 96) < abs(best.get("width", 0) - 96)):
                best = t
        if best is None:
            for t in md.get("thumbnails") or []:
                if best is None or t.get("width", 0) > best.get("width", 0):
                    best = t
        if best and best.get("relative_path"):
            p = os.path.join(base, os.path.dirname(filename), best["relative_path"])
            if os.path.exists(p):
                return p
        stem = os.path.splitext(os.path.basename(filename))[0]
        p = os.path.join(base, os.path.dirname(filename), ".thumbs", stem + "-96x96.png")
        return p if os.path.exists(p) else None

    @staticmethod
    def _moonraker_metadata(filename):
        url = MOONRAKER + "/server/files/metadata?filename=" + urllib.parse.quote(filename)
        with urllib.request.urlopen(url, timeout=3) as r:
            return json.loads(r.read().decode()).get("result", {})

    @staticmethod
    def _moonraker_last_job():
        url = MOONRAKER + "/server/history/list?limit=1&order=desc"  # newest job
        with urllib.request.urlopen(url, timeout=3) as r:
            jobs = json.loads(r.read().decode()).get("result", {}).get("jobs", [])
        return jobs[0] if jobs else None

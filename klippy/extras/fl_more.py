# "More" hub for the e3v3se display: the Fluidd features the stock menus lack (fans, tuning,
# bed mesh, timelapse, history, console, system), as one list-page engine.
#
# Every fixed word lives in LABELS / VALUES / TITLES below. The tjc-hmi renderer imports this
# file and bakes each one into a stored picture (English + Arabic, normal + selected), so the
# panel draws Arabic without fonts; numbers and file names stay live ASCII text.
#
# Safety: rows that heat, move, probe, restart or change a setting need a second press within
# 6 s ("Press again"); rows marked idle_only refuse while a job is printing or paused.
import collections
import json
import logging
import threading
import time
import urllib.parse
import urllib.request

MOONRAKER = "http://127.0.0.1:7125"

LABELS = {   # row labels: key -> (English, Arabic)
    "macros": ("Macros", "الماكروهات"),
    "fans": ("Fans", "المراوح"),
    "tuning": ("Tuning", "الضبط الدقيق"),
    "mesh": ("Bed mesh", "خريطة السرير"),
    "timelapse": ("Timelapse", "التصوير المتسارع"),
    "history": ("History", "السجل"),
    "console": ("Console", "الرسائل"),
    "system": ("System", "النظام"),
    "language": ("Language", "اللغة"),
    "partfan": ("Part fan", "مروحة القطعة"),
    "hotendfan": ("Hotend fan", "مروحة الرأس"),
    "speed": ("Speed", "السرعة"),
    "flow": ("Flow", "التدفق"),
    "pa": ("Pressure adv.", "تقدّم الضغط"),
    "rlen": ("Retract length", "طول السحب"),
    "rspeed": ("Retract speed", "سرعة السحب"),
    "profile": ("Profile", "الملف"),
    "range": ("Range", "المدى"),
    "calibrate": ("Calibrate", "معايرة"),
    "loadmesh": ("Load saved", "تحميل المحفوظ"),
    "clearmesh": ("Clear", "مسح"),
    "tl_on": ("Enabled", "التفعيل"),
    "tl_mode": ("Mode", "الوضع"),
    "tl_frames": ("Frames", "الإطارات"),
    "tl_render": ("Render video", "إنشاء الفيديو"),
    "mcu": ("MCU temp", "حرارة اللوحة"),
    "host": ("Host temp", "حرارة المضيف"),
    "cpu": ("CPU load", "حمل المعالج"),
    "mem": ("Free memory", "الذاكرة الحرة"),
    "beep": ("Beep", "تنبيه صوتي"),
    "motors": ("Motors off", "إيقاف المحركات"),
    "fwrestart": ("Firmware restart", "إعادة تشغيل اللوحة"),
    "restart": ("Klipper restart", "إعادة تشغيل Klipper"),
}
VALUES = {   # word values: key -> (English, Arabic)
    "on": ("On", "تشغيل"),
    "off": ("Off", "إيقاف"),
    "layermacro": ("Layer", "طبقة"),
    "hyperlapse": ("Hyperlapse", "متسارع"),
    "press": ("Confirm?", "تأكيد؟"),
    "sent": ("Done", "تم"),
    "busy": ("Not now", "غير متاح"),
    "completed": ("Done", "اكتملت"),
    "cancelled": ("Cancelled", "ملغاة"),
    "error": ("Error", "خطأ"),
    "klippy_shutdown": ("Stopped", "توقفت"),
    "in_progress": ("Printing", "تُطبع"),
}
TITLES = {   # page titles (stored words, like title_macros)
    "more": ("More", "المزيد"),
    "fans": ("Fans", "المراوح"),
    "tuning": ("Tuning", "الضبط الدقيق"),
    "mesh": ("Bed mesh", "خريطة السرير"),
    "timelapse": ("Timelapse", "التصوير المتسارع"),
    "history": ("History", "السجل"),
    "console": ("Console", "الرسائل"),
    "system": ("System", "النظام"),
}
HUB = ("macros", "fans", "tuning", "mesh", "timelapse", "history", "console", "system", "language")


class MoonIO:
    """Moonraker HTTP off the reactor thread; results delivered back in reactor context."""
    def __init__(self, reactor):
        self.reactor = reactor
        self.http = self._http          # harness replaces this

    def _http(self, method, path, params=None):
        url = MOONRAKER + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, data=(b"" if method == "POST" else None), method=method)
        with urllib.request.urlopen(req, timeout=4) as r:
            return json.loads(r.read().decode()).get("result")

    def call(self, method, path, params=None, done=None):
        def work():
            try:
                res = self.http(method, path, params)
            except Exception as e:
                logging.info("display: moonraker %s %s failed: %s", method, path, e)
                res = None
            if done is not None:
                if hasattr(self.reactor, "register_async_callback"):
                    self.reactor.register_async_callback(lambda et: done(res))
                else:
                    done(res)
        if hasattr(self.reactor, "register_async_callback"):
            threading.Thread(target=work, daemon=True).start()
        else:
            work()


class MorePagesMixin:
    MorePage = 43
    MP_H = 22
    MESH_Y0 = 28                 # heat map rows of the bed-mesh page
    MESH_CELL_H = 16

    # ---- state --------------------------------------------------------------------------
    def mp_setup(self):
        self.mp_page, self.mp_sel, self.mp_top = "hub", 0, 0
        self.mp_edit = None              # (row key, value) while the knob edits a value
        self.mp_armed = None             # (row key, time) waiting for the second press
        self.mp_note = {}                # row key -> ("sent"|"busy", time)
        self.mp_drawn = {}               # screen row -> what was drawn there
        self.mp_back_sel = {}            # page -> hub row to restore
        self.mp_tl = None                # timelapse settings (Moonraker)
        self.mp_tl_frames = None
        self.mp_hist = None
        self.mp_console = collections.deque(maxlen=60)
        self.mp_con_top = None
        self.moon = MoonIO(self.reactor)
        try:
            self.gcode.register_output_handler(self.mp_console_add)
        except Exception:
            pass

    def mp_console_add(self, msg):
        for line in str(msg).splitlines():
            line = line.strip()
            if not line or "DISPLAY_" in line or line.startswith("// DISPLAY"):
                continue
            if line.lstrip("/ ").startswith(("display tx:", "queue:", "reply pacing", "on-panel", "watchdog restarts")):
                continue                         # the screen's own diagnostics (DISPLAY_TX)
            self.mp_console.append(line[:200])

    # ---- data ---------------------------------------------------------------------------
    def _mp_status(self, name):
        try:
            return self.printer.lookup_object(name).get_status(self.reactor.monotonic()) or {}
        except Exception:
            return {}

    def mp_job_active(self):
        return (self.pd.job_Info or {}).get("state") in ("printing", "paused")

    def mp_rows(self):
        """Rows of the current page: dicts with k (label), kind, and per kind: val/get/set/..."""
        R = [{"k": "back", "kind": "back"}]
        pg = self.mp_page
        if pg == "hub":
            fan = self._mp_status("fan").get("speed")
            for k in HUB:
                row = {"k": k, "kind": "nav"}
                if k == "fans" and fan is not None:
                    row["val"] = "%d%%" % round(fan * 100)
                elif k == "timelapse" and self.mp_tl is not None:
                    row["vword"] = "on" if self.mp_tl.get("enabled") else "off"
                elif k == "mesh":
                    rng = self.mp_mesh_range()
                    if rng is not None:
                        row["val"] = "%.2fmm" % rng
                R.append(row)
        elif pg == "fans":
            fan = self._mp_status("fan")
            hf = self._mp_status("heater_fan hotend_fan")
            R.append({"k": "partfan", "kind": "edit", "get": lambda: round((fan.get("speed") or 0) * 100),
                      "lo": 0, "hi": 100, "step": 5, "fmt": "%d%%",
                      "gcode": lambda v: "M106 S%d" % round(v * 255 / 100.0)})
            R.append({"k": "hotendfan", "kind": "info",
                      "val": ("%d%%" % round((hf.get("speed") or 0) * 100)) if hf else "--"})
        elif pg == "tuning":
            gm = self._mp_status("gcode_move")
            ex = self._mp_status("extruder")
            fr = self._mp_status("firmware_retraction")
            R.append({"k": "speed", "kind": "edit", "get": lambda: round((gm.get("speed_factor") or 1) * 100),
                      "lo": 10, "hi": 300, "step": 5, "fmt": "%d%%", "gcode": lambda v: "M220 S%d" % v})
            R.append({"k": "flow", "kind": "edit", "get": lambda: round((gm.get("extrude_factor") or 1) * 100),
                      "lo": 50, "hi": 150, "step": 1, "fmt": "%d%%", "gcode": lambda v: "M221 S%d" % v})
            R.append({"k": "pa", "kind": "edit", "get": lambda: round(ex.get("pressure_advance") or 0, 3),
                      "lo": 0.0, "hi": 1.0, "step": 0.005, "fmt": "%.3f",
                      "gcode": lambda v: "SET_PRESSURE_ADVANCE ADVANCE=%.3f" % v})
            if fr:
                R.append({"k": "rlen", "kind": "edit", "get": lambda: round(fr.get("retract_length") or 0, 2),
                          "lo": 0.0, "hi": 10.0, "step": 0.05, "fmt": "%.2fmm",
                          "gcode": lambda v: "SET_RETRACTION RETRACT_LENGTH=%.2f" % v})
                R.append({"k": "rspeed", "kind": "edit", "get": lambda: round(fr.get("retract_speed") or 0),
                          "lo": 5, "hi": 100, "step": 5, "fmt": "%dmm/s",
                          "gcode": lambda v: "SET_RETRACTION RETRACT_SPEED=%d" % v})
        elif pg == "mesh":
            bm = self._mp_status("bed_mesh")
            rng = self.mp_mesh_range()
            R.append({"k": "profile", "kind": "info", "val": (bm.get("profile_name") or "-")[:10]})
            R.append({"k": "range", "kind": "info", "val": ("%.3fmm" % rng) if rng is not None else "--"})
            R.append({"k": "calibrate", "kind": "action", "confirm": True, "idle_only": True,
                      "gcode": "BED_MESH_FULL"})
            R.append({"k": "loadmesh", "kind": "action", "confirm": False, "idle_only": True,
                      "gcode": "BED_MESH_PROFILE LOAD=default"})
            R.append({"k": "clearmesh", "kind": "action", "confirm": True, "idle_only": True,
                      "gcode": "BED_MESH_CLEAR"})
        elif pg == "timelapse":
            tl = self.mp_tl or {}
            R.append({"k": "tl_on", "kind": "toggle", "vword": ("on" if tl.get("enabled") else "off") if tl else None,
                      "post": lambda: ("/machine/timelapse/settings", {"enabled": "false" if tl.get("enabled") else "true"})})
            mode = tl.get("mode")
            R.append({"k": "tl_mode", "kind": "toggle", "vword": mode if mode in ("layermacro", "hyperlapse") else None,
                      "post": lambda: ("/machine/timelapse/settings",
                                       {"mode": "layermacro" if tl.get("mode") == "hyperlapse" else "hyperlapse"})})
            R.append({"k": "tl_frames", "kind": "info",
                      "val": str(self.mp_tl_frames) if self.mp_tl_frames is not None else "--"})
            R.append({"k": "tl_render", "kind": "action", "confirm": True, "idle_only": True,
                      "post": lambda: ("/machine/timelapse/render", None)})
        elif pg == "history":
            for j in (self.mp_hist or [])[:12]:
                R.append({"k": None, "kind": "job", "text": (j.get("filename") or "").split("/")[-1],
                          "vword": j.get("status") if j.get("status") in VALUES else None,
                          "val": (j.get("status") or "")[:9]})
        elif pg == "system":
            mt = self._mp_status("temperature_sensor mcu_temp").get("temperature")
            ht = self._mp_status("temperature_sensor raspberry_pi").get("temperature")
            ss = self._mp_status("system_stats")
            R.append({"k": "mcu", "kind": "info", "val": ("%.0fC" % mt) if mt is not None else "--"})
            R.append({"k": "host", "kind": "info", "val": ("%.0fC" % ht) if ht is not None else "--"})
            R.append({"k": "cpu", "kind": "info", "val": ("%.2f" % ss["sysload"]) if "sysload" in ss else "--"})
            R.append({"k": "mem", "kind": "info",
                      "val": ("%dMB" % (ss["memavail"] // 1024)) if "memavail" in ss else "--"})
            R.append({"k": "beep", "kind": "action", "confirm": False, "gcode": "BEEP"})
            R.append({"k": "motors", "kind": "action", "confirm": False, "idle_only": True, "gcode": "M84"})
            R.append({"k": "fwrestart", "kind": "action", "confirm": True, "idle_only": True,
                      "gcode": "FIRMWARE_RESTART"})
            R.append({"k": "restart", "kind": "action", "confirm": True, "idle_only": True, "gcode": "RESTART"})
        return R

    def mp_mesh(self):
        """(matrix, active profile name): the loaded mesh, else the saved profile (after a
        restart Klipper has none loaded; the screen still shows what Load saved would load)."""
        bm = self._mp_status("bed_mesh")
        m = bm.get("probed_matrix") or []
        if m and m[0]:
            return m, bm.get("profile_name") or ""
        profs = bm.get("profiles") or {}
        p = profs.get("default") or (next(iter(profs.values())) if profs else None)
        return ((p or {}).get("points") or []), ""

    def mp_mesh_range(self):
        m = self.mp_mesh()[0]
        vals = [v for row in m for v in row]
        return (max(vals) - min(vals)) if vals else None

    def mp_fetch(self):
        """Moonraker-backed pages: refresh their data (async; redraw when it arrives)."""
        if self.mp_page in ("hub", "timelapse"):
            def got(res):
                if res is not None:
                    self.mp_tl = res
                    self.mp_redraw_values()
            self.moon.call("GET", "/machine/timelapse/settings", None, got)
            if self.mp_page == "timelapse":
                def frames(res):
                    if res is not None:
                        self.mp_tl_frames = res.get("count")
                        self.mp_redraw_values()
                self.moon.call("GET", "/machine/timelapse/lastframeinfo", None, frames)
        if self.mp_page == "history":
            def hist(res):
                if res is not None:
                    jobs = res.get("jobs") or []
                    sig = [(j.get("filename"), j.get("status")) for j in jobs[:12]]
                    old = [(j.get("filename"), j.get("status")) for j in (self.mp_hist or [])[:12]]
                    self.mp_hist = jobs
                    # only what changed (rows compare their signature): a full redraw on every
                    # fetch doubled the page time on the panel (373 ms)
                    if sig != old and self.checkkey == self.MorePage and self.mp_page == "history":
                        self.mp_draw()
            self.moon.call("GET", "/server/history/list", {"limit": 12, "order": "desc"}, hist)

    # ---- navigation ---------------------------------------------------------------------
    def Goto_More(self, page="hub", sel=None):
        self.checkkey = self.MorePage
        if page != "hub" and self.mp_page == "hub":
            self.mp_back_sel[page] = self.mp_sel
        self.mp_page = page
        self.mp_sel = sel if sel is not None else 0
        self.mp_top, self.mp_edit, self.mp_armed, self.mp_note = 0, None, None, {}
        self.mp_con_top = None
        native = bool(self.fl_pics) and self.fl_pic_id("back_norm_%s" % self.ui_lang) is not None
        if page == "console" or not native:
            self.fl_clear()
        else:
            self.lcd.cancel_bulk()               # what fl_clear does, minus the full-screen clear
            self._fl_title = self._fl_chipw = self._fl_hdr = None
            self._mp_entry_fills = True
        self.mp_draw(full=True)
        self._mp_entry_fills = False
        self.mp_fetch()

    def mp_back(self):
        if self.mp_page == "hub":
            self.Goto_MainMenu()
        else:
            prev = self.mp_page
            self.Goto_More("hub", sel=HUB.index(prev) + 1 if prev in HUB else 0)

    def HMI_More(self):
        enc = self.get_encoder_state()
        if enc == self.ENCODER_DIFF_NO:
            return
        cw = enc in (self.ENCODER_DIFF_CW, self.ENCODER_DIFF_FAST_CW)
        ccw = enc in (self.ENCODER_DIFF_CCW, self.ENCODER_DIFF_FAST_CCW)
        fast = enc in (self.ENCODER_DIFF_FAST_CW, self.ENCODER_DIFF_FAST_CCW)
        if self.mp_page == "console":
            if cw or ccw:
                self.mp_console_scroll((3 if fast else 1) * (1 if cw else -1))
            elif enc == self.ENCODER_DIFF_ENTER:
                self.mp_back()
            return
        rows = self.mp_rows()
        if self.mp_edit is not None and (cw or ccw):
            row = next((r for r in rows if r["k"] == self.mp_edit[0]), None)
            if row is not None:
                v = self.mp_edit[1] + (row["step"] * (5 if fast else 1)) * (1 if cw else -1)
                v = max(row["lo"], min(row["hi"], round(v, 4)))
                self.mp_edit = (row["k"], v)
                self.fl_coalesce("mp", self.mp_draw)
            return
        if cw or ccw:
            n = len(rows)
            new = max(0, min(n - 1, self.mp_sel + (3 if fast else 1) * (1 if cw else -1)))
            if new != self.mp_sel:
                self.mp_sel, self.mp_armed = new, None
                self.fl_coalesce("mp", self.mp_draw)      # latest-wins under fast spinning
            return
        if enc != self.ENCODER_DIFF_ENTER:
            return
        row = rows[self.mp_sel] if self.mp_sel < len(rows) else None
        if row is None:
            return
        kind = row["kind"]
        if kind == "back":
            self.mp_back()
        elif kind == "nav":
            if row["k"] == "macros":
                self._mac_from_hub = True
                self.Goto_Macros()
            elif row["k"] == "language":
                self.Goto_Language()
            else:
                self.Goto_More(row["k"])
        elif kind == "edit":
            if self.mp_edit is None:
                self.mp_edit = (row["k"], row["get"]())
            else:
                v = self.mp_edit[1]
                self.mp_edit = None
                self.fl_run_gcode(row["gcode"](v))
                self.mp_note[row["k"]] = ("sent", time.time())
            self.mp_draw_row(self.mp_sel, rows)
        elif kind in ("action", "toggle"):
            if row.get("idle_only") and self.mp_job_active():
                self.mp_note[row["k"]] = ("busy", time.time())
                self.mp_draw_row(self.mp_sel, rows)
                return
            if row.get("confirm"):
                a = self.mp_armed
                if not (a and a[0] == row["k"] and time.time() - a[1] < 6):
                    self.mp_armed = (row["k"], time.time())
                    self.mp_draw_row(self.mp_sel, rows)
                    return
            self.mp_armed = None
            if "gcode" in row:
                self.fl_run_gcode(row["gcode"])
            elif "post" in row:
                path, params = row["post"]()
                self.moon.call("POST", path, params, lambda res: self.mp_fetch())
            self.mp_note[row["k"]] = ("sent", time.time())
            self.mp_draw_row(self.mp_sel, rows)

    def mp_tick(self):
        """Once a second: expire notes/arming, refresh changed values (only what changed)."""
        now = time.time()
        for k, (what, t) in list(self.mp_note.items()):
            if now - t > 3:
                del self.mp_note[k]
        if self.mp_armed and now - self.mp_armed[1] > 6:
            self.mp_armed = None
        if now - getattr(self, "_mp_fetch_t", 0) >= 10 and self.mp_page in ("hub", "timelapse"):
            self._mp_fetch_t = now
            self.mp_fetch()
        if self.mp_page == "console":
            self.mp_console_draw()
        else:
            if self.mp_page == "mesh":
                self.mp_mesh_draw()
            self.mp_redraw_values()

    # ---- drawing ------------------------------------------------------------------------
    def mp_y0(self):
        return self.MESH_Y0 + 7 * self.MESH_CELL_H + 6 if self.mp_page == "mesh" else 30

    def mp_nrows(self):
        return (316 - self.mp_y0()) // self.MP_H

    def mp_draw(self, full=False):
        if self.checkkey != self.MorePage:
            return
        if self.mp_page == "console":
            if full:
                self.mp_title()
            self.mp_console_draw(full)
            return
        rows = self.mp_rows()
        nvis = self.mp_nrows()
        top0 = self.mp_top
        if self.mp_sel < self.mp_top:
            self.mp_top = self.mp_sel
        if self.mp_sel >= self.mp_top + nvis:
            self.mp_top = self.mp_sel - nvis + 1
        if full:
            self.mp_drawn = {}
            self.mp_title()
        scrolled = full or top0 != self.mp_top
        todo = [self.mp_top + r for r in range(nvis)
                if scrolled or self.mp_drawn.get(r) != self.mp_row_sig(self.mp_top + r, rows)]
        extra = self.mp_page_fills() if getattr(self, "_mp_entry_fills", False) else None
        self.mp_draw_rows(todo, rows, extra)
        if full and self.mp_page == "mesh":
            # mesh lines natively, right behind the rows (merges into the same dip)
            self._mp_mesh_key = None
            with self.fl_native():
                self.mp_mesh_draw()

    def mp_title_text(self):
        return TITLES.get(self.mp_page, ("More", ""))[0]

    def mp_title(self):
        key = "title_" + ("more" if self.mp_page == "hub" else self.mp_page)
        if not (self.fl_pics and self.fl_word(key, 0, 2, 150, 22)):
            lcd = self.lcd
            t = self.mp_title_text()
            lcd.draw_rectangle(1, self.FL_PAGE, 0, 0, 239, 25)
            if self.rtl:
                lcd.draw_string(True, lcd.font_r8x16, self.FL_TEXT, self.FL_PAGE, 232 - 8 * len(t), 4, t)
            else:
                lcd.draw_string(True, lcd.font_r8x16, self.FL_TEXT, self.FL_PAGE, 8, 4, t)

    def mp_row_value(self, row):
        """(text or None, value-word key or None, color) for the right side of a row."""
        k = row.get("k")
        note = self.mp_note.get(k)
        if self.mp_armed and self.mp_armed[0] == k:
            return None, "press", self.FL_WARN
        if note:
            return None, note[0], (self.FL_OK if note[0] == "sent" else self.FL_WARN)
        if row["kind"] == "edit":
            if self.mp_edit and self.mp_edit[0] == k:
                return "<" + (row["fmt"] % self.mp_edit[1]) + ">", None, self.FL_WARN
            return row["fmt"] % row["get"](), None, self.FL_TEXT
        if row.get("vword"):
            return None, row["vword"], self.FL_TEXT
        if row.get("val") is not None:
            return row["val"], None, self.FL_DIM
        if row["kind"] == "nav":
            return ("<" if self.rtl else ">"), None, self.FL_DIM
        return None, None, self.FL_DIM

    def mp_row_sig(self, i, rows):
        if i >= len(rows):
            return ("empty",)
        row = rows[i]
        return (row.get("k"), row.get("text"), i == self.mp_sel, self.mp_row_value(row)[:2], self.ui_lang)

    def mp_redraw_values(self):
        if self.checkkey != self.MorePage or self.mp_page == "console":
            return
        rows = self.mp_rows()
        self.mp_draw_rows([self.mp_top + r for r in range(self.mp_nrows())
                           if self.mp_drawn.get(r) != self.mp_row_sig(self.mp_top + r, rows)], rows)

    def mp_draw_row(self, i, rows):
        self.mp_draw_rows([i], rows)

    def mp_draw_rows(self, idxs, rows, extra=None):
        """All rows in ONE native dip (pictures + the panel's own fill/xstr), so a moving bar
        changes as one piece; a text area is a single xstr box that paints its own background
        (separate fill-then-text blanked whole lists for a frame or two on the panel).
        `extra`: native fills that complete a page (gaps, margins) in the same dip."""
        ops = list(extra or [])
        for i in idxs:
            self._mp_row_ops(i, rows, ops)
        if not ops:
            return
        lcd = self.lcd
        native = bool(self.fl_pics) and self.fl_pic_id("back_norm_%s" % self.ui_lang) is not None
        if native:
            items = []
            for op in ops:
                if op[0] == "pic":
                    items.append(op[1:])
                elif op[0] == "fill":
                    items.append(op)
                else:                                   # ("box", fill, x0, x1, y, y2, text, align, edge, col)
                    _, fill, x0, x1, y, y2, t, al, edge, col = op
                    h = y2 - y + 1
                    if not t:
                        items.append(("fill", x0, y, x1 - x0 + 1, h, fill))
                    elif al == "l":
                        if edge > x0:
                            items.append(("fill", x0, y, edge - x0, h, fill))
                        items.append(("xstr", edge, y, x1 - edge + 1, h, lcd.font_r8x16, col, fill, 0, t))
                    else:                       # right-aligned: exact position, no xcen=2
                        tx = edge + 1 - 8 * len(t)
                        items.append(("fill", x0, y, x1 - x0 + 1, h, fill))
                        items.append(("xstr", tx, y, 8 * len(t), h, lcd.font_r8x16, col, fill, 0, t))
            lcd.draw_pictures(items)
            return
        for op in ops:                                  # drawn mode (no stored pictures)
            if op[0] == "fill":
                _, x, y, w, h, c = op
                lcd.draw_rectangle(1, c, x, y, x + w - 1, y + h - 1)
            elif op[0] == "box":
                _, fill, x0, x1, y, y2, t, al, edge, col = op
                lcd.draw_rectangle(1, fill, x0, y, x1, y2)
                if t:
                    lcd.draw_string(True, lcd.font_r8x16, col, fill, edge if al == "l" else edge + 1 - 8 * len(t),
                                    y + 2, t)

    def _mp_row_ops(self, i, rows, ops):
        r = i - self.mp_top
        if r < 0 or r >= self.mp_nrows():
            return
        y = self.mp_y0() + r * self.MP_H
        y2 = y + self.MP_H - 3
        self.mp_drawn[r] = self.mp_row_sig(i, rows)
        if i >= len(rows):
            ops.append(("box", self.FL_PAGE, 4, 235, y, y2, "", "l", 4, 0))
            return
        row, sel = rows[i], i == self.mp_sel
        fill = self.FL_PRIMARY if sel else self.FL_PAGE
        usepics = bool(self.fl_pics) and self.fl_pic_id("back_norm_%s" % self.ui_lang) is not None
        fg = 0xFFFF if sel else self.FL_TEXT
        rtl = self.rtl
        if row["kind"] == "back":
            if usepics:
                ops.append(("pic", self.fl_pic_id("back_%s_%s" % ("sel" if sel else "norm", self.ui_lang)), 4, y, 232, 20, None))
            else:
                ops.append(("box", fill, 4, 235, y, y2, "Back", "r" if rtl else "l", 227 if rtl else 12, fg))
            return
        txt, vword, vcol = self.mp_row_value(row)
        sn = "s" if sel else "n"
        # two areas that never overlap: label (en 4..153 / ar 86..235), value (en 154..235 / ar 4..85)
        lab = (86, 235) if rtl else (4, 153)
        val = (4, 85) if rtl else (154, 235)
        lab_pic = None
        if row["kind"] != "job" and usepics:
            lab_pic = self.fl_pic_id("rl_%s_%s_%s" % (row["k"], self.ui_lang, sn))
        val_pic = self.fl_pic_id("v_%s_%s_%s" % (vword, self.ui_lang, sn)) if (vword and usepics) else None
        if lab_pic is not None:
            ops.append(("pic", lab_pic, lab[0], y, 150, 20, None))
        else:
            t = row["text"][:17] if row["kind"] == "job" else LABELS.get(row["k"], (row["k"], ""))[0]
            ops.append(("box", fill, lab[0], lab[1], y, y2, t, "r" if rtl else "l", 227 if rtl else 12, fg))
        if val_pic is not None:
            ops.append(("pic", val_pic, val[0] + 1, y, 80, 20, None))
            ops.append(("fill", val[0], y, 1, y2 - y + 1, fill))
            ops.append(("fill", val[1], y, 1, y2 - y + 1, fill))
            return
        if vword:
            txt = VALUES.get(vword, (vword, ""))[0]
        txt = (txt or "")[:10]
        col = 0xFFFF if sel else vcol                   # orange on the blue bar is unreadable
        ops.append(("box", fill, val[0], val[1], y, y2, txt, "l" if rtl else "r", 12 if rtl else 227, col))

    def mp_page_fills(self):
        """Native fills for everything a More page does not paint itself (title strip, row
        gaps, margins, below the rows): page entry without a full-screen clear."""
        P = self.FL_PAGE
        y0, n, H = self.mp_y0(), self.mp_nrows(), self.MP_H
        # the title word is 150 px at x=0 (en) or mirrored to x=90 (ar)
        f = [("fill", 0, 0, 240, 2, P), ("fill", 0 if self.rtl else 150, 2, 90, 22, P)]
        if self.mp_page == "mesh":
            my1 = self.MESH_Y0 + 7 * self.MESH_CELL_H + 4
            f += [("fill", 0, 24, 240, self.MESH_Y0 - 2 - 24, P), ("fill", 0, my1, 240, y0 - my1, P)]
        else:
            f.append(("fill", 0, 24, 240, y0 - 24, P))
        f += [("fill", 0, y0, 4, 320 - y0, P), ("fill", 236, y0, 4, 320 - y0, P)]
        for r in range(n):
            f.append(("fill", 4, y0 + r * H + H - 2, 232, 2, P))
        yb = y0 + n * H
        if yb < 320:
            f.append(("fill", 4, yb, 232, 320 - yb, P))
        return f

    # ---- bed mesh heat map ----------------------------------------------------------------
    @staticmethod
    def mp_heat(v, r):
        """blue (low) - green (0) - red (high), RGB565."""
        t = max(-1.0, min(1.0, v / r)) if r else 0.0
        if t < 0:
            R, G, B = 0, int(200 * (1 + t)), int(255 * -t)
        else:
            R, G, B = int(255 * t), int(200 * (1 - t)), 0
        return ((R >> 3) << 11) | ((G >> 2) << 5) | (B >> 3)

    def mp_mesh_draw(self):
        """3D wireframe of the mesh (isometric, height exaggerated, lines coloured by height),
        like Fluidd's mesh view; built from the panel's own line command (~1.5 KB)."""
        m, active = self.mp_mesh()
        key = (json.dumps(m), active)
        if key == getattr(self, "_mp_mesh_key", None):
            return
        self._mp_mesh_key = key
        lcd = self.lcd
        y0, y1 = self.MESH_Y0, self.MESH_Y0 + 7 * self.MESH_CELL_H + 3
        lcd.draw_rectangle(1, self.FL_PAGE, 0, y0 - 2, 239, y1)
        if not m or not m[0]:
            lcd.draw_string(True, lcd.font_r8x16, self.FL_DIM, self.FL_PAGE, 112, (y0 + y1) // 2 - 8, "--")
            return
        ny, nx = len(m), len(m[0])
        vals = [v for row in m for v in row]
        lo, hi = min(vals), max(vals)
        r = max(0.05, max(abs(lo), abs(hi)))
        zpx = 30.0                                # the full height range spans 30 px
        span = (hi - lo) or 1.0
        n = (nx - 1) + (ny - 1)
        b = (y1 - y0 - zpx - 6) / float(n)       # fit: depth + height inside the map area
        a = min(2 * b, 220.0 / n)                 # half-width of one cell diagonal
        top = y0 + zpx + 2
        cx = 120

        def P(i, j):                              # i: x index, j: y index (0 = front)
            z = (m[j][i] - lo) / span * zpx
            return (int(round(cx + (i - j) * a)), int(round(top + ((nx - 1 - i) + (ny - 1 - j)) * b - z)))
        # far lines first so near ones draw on top
        segs = []
        for j in range(ny):
            for i in range(nx):
                if i + 1 < nx:
                    segs.append(((nx - 1 - i) + (ny - 1 - j), (m[j][i] + m[j][i + 1]) / 2, P(i, j), P(i + 1, j)))
                if j + 1 < ny:
                    segs.append(((nx - 1 - i) + (ny - 1 - j), (m[j][i] + m[j + 1][i]) / 2, P(i, j), P(i, j + 1)))
        segs.sort(key=lambda t: -t[0])
        for _, v, (xa, ya), (xb, yb) in segs:
            lcd.draw_line(self.mp_heat((v - lo) / span * 2 - 1, 1.0), xa, ya, xb, yb)   # lowest blue .. highest red
        # front corner marker: where X0/Y0 is
        fx, fy = P(0, 0)
        lcd.draw_rectangle(1, self.FL_DIM, fx - 1, fy + 2, fx + 1, fy + 3)   # inside the map area

    # ---- console --------------------------------------------------------------------------
    CON_Y0, CON_LH, CON_COLS = 30, 14, 29

    def mp_console_lines(self):
        out = []
        for msg in self.mp_console:
            m = msg[3:] if msg.startswith("// ") else msg
            while m:
                out.append(m[:self.CON_COLS]); m = m[self.CON_COLS:]
        return out

    def mp_console_scroll(self, d):
        lines = self.mp_console_lines()
        n = (316 - self.CON_Y0) // self.CON_LH
        last = max(0, len(lines) - n)
        top = last if self.mp_con_top is None else self.mp_con_top
        top = max(0, min(last, top + d))
        self.mp_con_top = None if top >= last else top
        self.mp_console_draw()

    def mp_console_draw(self, full=False):
        lcd = self.lcd
        lines = self.mp_console_lines()
        n = (316 - self.CON_Y0) // self.CON_LH
        top = max(0, len(lines) - n) if self.mp_con_top is None else self.mp_con_top
        view = lines[top:top + n]
        if full:
            self._mp_con_view = None
        prev = getattr(self, "_mp_con_view", None) or []
        for k in range(n):
            t = view[k] if k < len(view) else ""
            if not full and k < len(prev) and prev[k] == t:
                continue
            lcd.draw_string(True, lcd.font_r8x12, self.FL_TEXT, self.FL_PAGE, 4, self.CON_Y0 + k * self.CON_LH,
                            "%-*s" % (self.CON_COLS, t))
        self._mp_con_view = view + [""] * (n - len(view))

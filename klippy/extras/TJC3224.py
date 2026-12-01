import logging
import time
import math

class TJC3224_LCD:
    """
    Class representing the control interface for a TJC3224 LCD display.

    This class is based on the T5UIC1_LCD class from the DWIN_T5UIC1_LCD
    repository available on (https://github.com/odwdinc/DWIN_T5UIC1_LCD)
    for the TJC3224_011N display (3.2 inch, 240x320 pixels, no touch) used
    on 3d printers from creality. Most of the instructions are compatible
    with DWIN T5L instruction set available on the manufacturer website
    (https://www.dwin-global.com/uploads/T5L_TA-Instruction-Set-Development-Guide.pdf)
    """

    # Display resolution
    screen_width = 240
    screen_height = 320

    # Data frame structure
    data_frame_head = b"\xAA"
    data_frame_tail = [0xCC, 0x33, 0xC3, 0x3C]
    data_frame = []

    # Font size registers (for unicode and 8 bit text mode)
    font_8x8 = 0x00
    font_6x12 = 0x01
    font_8x16 = 0x02
    font_12x24 = 0x03
    font_16x32 = 0x04
    font_20x40 = 0x05
    font_24x48 = 0x06
    font_28x56 = 0x07
    font_32x64 = 0x08
    # true glyph cells of this panel (measured); use these in new code
    font_r8x12 = 0x00
    font_r8x16 = 0x01
    font_r10x20 = 0x02
    font_r12x24 = 0x03
    font_r14x28 = 0x04
    font_r16x32 = 0x05
    font_r20x40 = 0x06

    # Colors
    color_white = 0xFFFF
    color_black = 0x0000

    # Instructions
    cmd_handshake = 0x00
    cmd_draw_value = 0x14
    cmd_set_palette = 0x40
    cmd_draw_line = 0x51
    cmd_clear_screen = 0x52
    cmd_draw_rectangle = 0x59
    cmd_fill_rectangle = 0x5B
    cmd_reverse_color_area = 0x5C
    cmd_backlight_brightness = 0x5F
    cmd_show_image = 0x70
    cmd_move_screen_area = 0x09
    cmd_draw_icon = 0x97
    cmd_draw_text = 0x98

    # Alias for extra commands
    direction_up = 0x02
    direction_down = 0x03

    def __init__(self, serial):
        """
        Initializes the TJC3224_LCD object.

        Args:
            serial : Serial object to send messages.
        """
        self.serial = serial
        # per-instance frame (upstream #152: the class-level list grew on every klippy restart)
        self.data_frame = self.data_frame_head
        # paced transmit queue: the MCU serial_bridge TX buffer is 192 bytes and silently drops
        # what does not fit, while the UART drains ~11.5 bytes/ms at 115200. We send at most
        # TX_BUDGET bytes every TX_PERIOD seconds from a reactor timer (never sleeping in klippy).
        self.reactor = None
        self._txq = bytearray()
        self._tx_timer = None
        self._tx_next_ok = 0.0
        # low-priority bulk groups (thumbnails): [palette_frame, [frames...]]; drained only when
        # the normal queue is empty; palette re-sent if anything else went out in between
        self._bulk = []
        self._nbulk = []                   # low-priority NATIVE dips (thumbnails in picture mode)
        self._bulk_pal_ok = False
        # last opaque text/number drawn at each (cmd, x, y): identical redraws are skipped
        self._drawn = {}
        self._tx_barriers = []      # [[bytes until barrier, hold seconds]] in _txq order
        self.last_sent = True
    
    def init_display(self):
        print("Sending handshake... ")
        while not self.handshake():
            pass
        print("Handshake response: OK.")

    def byte(self, bool_val):
        """
        Appends a single-byte value to the data frame.

        :param bval: The byte value to be appended.
        :type bval: int
        """
        self.data_frame += int(bool_val).to_bytes(1, byteorder="big")

    def word(self, word_val):
        """
        Appends a two-byte value to the data frame.

        :param wval: The two-byte value to be appended.
        :type wval: int
        """
        self.data_frame += int(word_val).to_bytes(2, byteorder="big")

    def long(self, long_val):
        """
        Appends a four-byte value to the data frame.

        :param lval: The four-byte value to be appended.
        :type lval: int
        """
        self.data_frame += int(long_val).to_bytes(4, byteorder="big", signed=True)

    def double_64(self, double_val):
        """
        Appends an eight-byte value to the data frame.

        :param dval: The eight-byte value to be appended.
        :type value: int
        """
        self.data_frame += int(double_val).to_bytes(8, byteorder="big")

    def string(self, string):
        """
        Appends a UTF-8 encoded string to the data frame.

        :param string: The string to be appended.
        :type string: str
        """
        self.data_frame += string.encode("utf-8")

    # bytes per TX_PERIOD. The board's serial-bridge buffer limits it: stock firmware (192 B)
    # corrupts frames above ~48; firmware with the 255 B buffer runs 110 at 115200 and 190 at
    # 230400. The display module raises these after reading the board's buffer size.
    TX_BUDGET = 48
    TX_BUDGET_FULL = 110
    TX_BUDGET_FAST = 190
    # while printing the display shares the 250000-baud USB link with motion commands: keep it at
    # the rate that ran during real prints (audit); full speed only when idle
    TX_BUDGET_BUSY = 40
    busy = False
    last_sent = True
    TX_PERIOD = 0.010
    TX_CHUNK = 48

    def attach_reactor(self, reactor):
        self.reactor = reactor
        self._tx_timer = reactor.register_timer(self._tx_flush)

    def _raw_write(self, data):
        for i in range(0, len(data), self.TX_CHUNK):
            self.serial.write(bytes(data[i:i + self.TX_CHUNK]))

    def _tx_flush(self, eventtime):
        if not self._txq and not self._bulk and not getattr(self, "_nbulk", None):
            return self.reactor.NEVER
        if eventtime < self._tx_next_ok:
            return self._tx_next_ok
        if not self._txq and not self._bulk and self._nbulk and not getattr(self, "_ack", None):
            # next low-priority native chunk (nothing else waiting)
            self.draw_pictures(self._nbulk.pop(0), allow_merge=False)
        if getattr(self, "_ack", None):          # replies never came: the hold was the timeout
            c = getattr(self, "_rx_count", {}) or {}
            self._ack_log = (getattr(self, "_ack_log", []) + [("timeout", self._ack[0], self._ack[1], dict(c))])[-12:]
            self._ack = None
            self.acks_timeout = getattr(self, "acks_timeout", 0) + 1
        self._tx_next_ok = eventtime + self.TX_PERIOD
        out = bytearray()
        budget = self.TX_BUDGET_BUSY if self.busy else self.TX_BUDGET
        hold = None
        if self._txq:
            n = min(len(self._txq), budget)
            bars = self._tx_barriers
            if bars and bars[0][0] <= n:
                n = bars[0][0]                   # stop exactly at the end of a picture dip
                b0 = bars.pop(0)
                hold = b0[1]
                if len(b0) > 2 and b0[2] == "mark":
                    # on-panel timing by marker id (works with pacing on or off)
                    kt = getattr(self, "key_t", None)
                    self.key_t = None
                    sent = self.__dict__.setdefault("_mark_sent", {})
                    sent[b0[3]] = (eventtime, kt)
                if len(b0) > 2 and self.ACK_PACING:
                    self._ack = [b0[2], b0[3]]   # wait for the marker / fence reply (hold = timeout)
                    self._ack_t0 = eventtime
                    self._rx_count = {"native": 0, "dwin": 0, "mark": None}
            for b in bars:
                b[0] -= n
            out += self._txq[:n]
            del self._txq[:n]
            self._bulk_pal_ok = False          # something else went out: palette may differ
        while hold is None and self._bulk and not self._txq and len(out) < budget:
            pal, frames = self._bulk[0]
            if not self._bulk_pal_ok:
                if len(out) + len(pal) > budget:
                    break
                out += pal
                self._bulk_pal_ok = True
            while frames and len(out) + len(frames[0]) <= budget:
                out += frames.pop(0)
                self._bulk_since_dip = True
            if frames:
                break
            self._bulk.pop(0)
            self._bulk_pal_ok = False
            if not self._bulk and getattr(self, "bulk_done_cb", None):
                cb, self.bulk_done_cb = self.bulk_done_cb, None
                try:
                    cb()
                except Exception:
                    logging.exception("TJC3224: bulk_done_cb failed")
        t0 = getattr(self, "lat_t0", None)
        if t0 is not None and out:               # DISPLAY_KEY latency probe: key -> first bytes out
            self.lat_last = eventtime - t0
            self.lat_t0 = None
        try:
            if out:
                self._raw_write(out)
                self._tx_last = eventtime
        except Exception as e:
            if not getattr(self, "_tx_error_logged", False):
                self._tx_error_logged = True
                if isinstance(e, AttributeError):   # board not connected yet: no bridge to write to
                    logging.info("TJC3224: board not connected, dropping %d queued display bytes", len(self._txq))
                else:
                    logging.exception("TJC3224: display write failed, dropping %d queued bytes", len(self._txq))
            self._txq = bytearray()
            self._tx_barriers = []
            self._bulk = []
            self.invalidate()
            self.status_valid = False
            return self.reactor.NEVER
        if hold is not None:
            # the panel is decoding a stored picture: anything sent now would overflow its input
            # buffer and be dropped silently (seen on the panel)
            self._tx_next_ok = eventtime + max(self.TX_PERIOD, hold)
            return self._tx_next_ok if (self._txq or self._bulk or self._nbulk) else self.reactor.NEVER
        return eventtime + self.TX_PERIOD if (self._txq or self._bulk or self._nbulk) else self.reactor.NEVER

    ACK_PACING = True

    def kick(self):
        """Watchdog from the display's 0.5 s update: bytes waiting but no flush pending (a
        missed timer start would freeze the screen) -> restart the flush."""
        if getattr(self, "reactor", None) is None or getattr(self, "_tx_timer", None) is None:
            return
        if getattr(self, "_txq", None) or getattr(self, "_bulk", None) or getattr(self, "_nbulk", None):
            now = self.reactor.monotonic()
            if now > self._tx_next_ok + 1.5:
                self.kicks = getattr(self, "kicks", 0) + 1
                self.reactor.update_timer(self._tx_timer, now)

    def _dip_timeout(self, ncmd, area):
        """Upper bound only (the marker normally opens the barrier much sooner): measured on the
        panel ~20 ms per full-screen picture and ~5-10 ms per command, plus the reply poll."""
        guess = self.PIC_HOLD_BASE + self.PIC_HOLD_FULL * area / 76800.0
        return min(1.0, max(guess, 0.06 + 0.010 * ncmd + 0.05 * area / 76800.0))

    def on_rx(self, data):
        """Bytes from the screen: count native replies (xx .. ff ff ff) and stock-program frames
        (AA .. CC 33 C3 3C); a pending dip/fence barrier opens as soon as its replies are in."""
        buf = getattr(self, "_rxbuf", bytearray()) + bytes(data)
        tail = bytes(self.data_frame_tail)
        cnt = getattr(self, "_rx_count", None)
        while buf:
            if buf[0] == 0xA5:
                if len(buf) < 2:
                    break
                mid = buf[1]; del buf[:2]
                if cnt is not None:
                    cnt["mark"] = mid
                cb = getattr(self, "_mark_cb", {}).pop(mid, None)
                if cb is not None and getattr(self, "reactor", None) is not None:
                    cb(self.reactor.monotonic())
                ms = getattr(self, "_mark_sent", {}).pop(mid, None)
                if ms is not None and getattr(self, "reactor", None) is not None:
                    now = self.reactor.monotonic()
                    st = self.__dict__.setdefault("panel_stats", {"dip": [], "key": [], "fence": []})
                    st["dip"].append(now - ms[0])
                    if ms[1] is not None:
                        st["key"].append(now - ms[1])
                    for v in st.values():
                        del v[:-2000]
                ack = getattr(self, "_ack", None)
                if ack and ack[0] == "mark" and ack[1] == mid:
                    self._ack_release(cnt)
                continue
            if buf[0] == 0xAA:
                j = buf.find(tail)
                if j < 0:
                    break
                del buf[:j + len(tail)]
                kind = "dwin"
            else:
                j = buf.find(b"\xff\xff\xff")
                if j < 0:
                    break
                del buf[:j + 3]
                kind = "native"
            if cnt is not None:
                cnt[kind] += 1
            if kind == "dwin" and getattr(self, "reactor", None) is not None:
                self.dwin_last = self.reactor.monotonic()
            ack = getattr(self, "_ack", None)
            if ack and ack[0] == "dwin" and kind == "dwin" and cnt is not None and cnt["dwin"] >= ack[1]:
                self._ack_release(cnt)
        self._rxbuf = buf if len(buf) < 256 else bytearray()

    def _ack_release(self, cnt):
        ack = self._ack
        if ack[0] == "dwin" and getattr(self, "reactor", None) is not None and getattr(self, "_ack_t0", None):
            st = self.__dict__.setdefault("panel_stats", {"dip": [], "key": [], "fence": []})
            st["fence"].append(self.reactor.monotonic() - self._ack_t0)
        self._ack_log = (getattr(self, "_ack_log", []) + [("ok", ack[0], ack[1], dict(cnt or {}))])[-12:]
        self._ack = None
        self.acks_ok = getattr(self, "acks_ok", 0) + 1
        if getattr(self, "reactor", None) is not None and self._tx_timer is not None:
            # resume now, but never two budgets in one 10 ms window (board buffer 255 B)
            now = max(self.reactor.monotonic(), getattr(self, "_tx_last", 0) + self.TX_PERIOD)
            self._tx_next_ok = now
            self.reactor.update_timer(self._tx_timer, now)

    @staticmethod
    def _w(f, i):
        return (f[i] << 8) | f[i + 1]

    # glyph cell (w, h) per font size code, used for on-screen bounding boxes
    # REAL cell sizes, measured on the panel (font ids 0-8; 6-8 are
    # all 20x40). The font_WxH names above are the legacy (wrong) labels kept for stock code.
    FONT_CELL = {0: (8, 12), 1: (8, 16), 2: (10, 20), 3: (12, 24), 4: (14, 28),
                 5: (16, 32), 6: (20, 40), 7: (20, 40), 8: (20, 40)}
    # status bar zone (set by the display); any foreign draw touching it marks it damaged
    status_zone_top = None
    icon_damage_h = 35      # damage height assumed for icons; menu rows set 31 (their row ends there)
    status_valid = False
    _status_drawing = False

    def _bbox(self, f):
        """Screen box a frame paints, (x0, y0, x1, y1) inclusive, or None if it paints nothing."""
        cmd = f[1] if len(f) > 1 else None
        W, H = self.screen_width - 1, self.screen_height - 1
        if cmd == self.cmd_move_screen_area and len(f) >= 15 and (f[2] & 0x7F) in (2, 3):
            # scroll modes (2/3) only move pixels inside their region (seen frame by frame);
            # mode 0/1 copies from image memory to elsewhere: keep the full-screen box
            return (self._w(f, 7), self._w(f, 9), min(W, self._w(f, 11)), min(H, self._w(f, 13)))
        if cmd in (self.cmd_clear_screen, self.cmd_move_screen_area, self.cmd_show_image):
            return (0, 0, W, H)
        if cmd in (self.cmd_fill_rectangle, self.cmd_draw_rectangle,
                   self.cmd_reverse_color_area, self.cmd_draw_line) and len(f) >= 10:
            xs, ys, xe, ye = (self._w(f, 2 + 2 * k) for k in range(4))
            return (min(xs, xe), min(ys, ye), max(xs, xe), max(ys, ye))
        if cmd == self.cmd_draw_text and len(f) >= 17:
            cw, ch = self.FONT_CELL.get(f[8], (32, 64))
            x, y = self._w(f, 2), self._w(f, 4)
            return (x, y, min(W, x + cw * max(1, len(f) - 17) - 1), min(H, y + ch - 1))
        if cmd == self.cmd_draw_value and len(f) >= 13:
            cw, ch = self.FONT_CELL.get(f[2] & 0x0F, (32, 64))
            x, y = self._w(f, 9), self._w(f, 11)
            ndig = f[7] + (f[8] + 1 if f[8] else 0)
            return (x, y, min(W, x + cw * ndig - 1), min(H, y + ch - 1))
        if cmd == self.cmd_draw_icon and len(f) >= 6:
            x, y = self._w(f, 2), self._w(f, 4)
            # damage footprint: stock icons outside the main-menu tiles are <= ~100x35
            # (e.g. preview buttons framed 225..260); cache forgetting uses right/below instead
            return (x, y, x + 100, y + self.icon_damage_h)
        if cmd in (self.cmd_set_palette, self.cmd_backlight_brightness, self.cmd_handshake):
            return None
        return (0, 0, W, H)

    @staticmethod
    def _overlap(a, b):
        # a shared edge of 1 px (adjacent cells such as "12" ":" "05") does not count: the layout
        # repaints both in a fixed order, so the final pixels are the same either way
        return (min(a[2], b[2]) - max(a[0], b[0]) >= 1 and
                min(a[3], b[3]) - max(a[1], b[1]) >= 1)

    def _track(self, f):
        """Bookkeeping for one frame. Returns False if it repeats what is already on screen."""
        if len(f) < 2:
            return True
        cmd = f[1]
        box = self._bbox(f)
        if box is None:
            return True
        key = None
        own = box
        if cmd == self.cmd_draw_text and len(f) > 7 and f[7] & 0x40:
            key = (cmd, self._w(f, 2), self._w(f, 4))
        elif cmd == self.cmd_draw_value and len(f) > 12 and f[2] & 0x80:
            key = (cmd, self._w(f, 9), self._w(f, 11))
        elif cmd == self.cmd_draw_icon and len(f) > 7 and f[7] & 0x01:
            key = (cmd, self._w(f, 2), self._w(f, 4))
            # real icon size unknown: claim a big footprint so anything near it forces a repaint
            own = (box[0], box[1], min(self.screen_width - 1, box[0] + 109),
                   min(self.screen_height - 1, box[1] + 124))
        if key is not None:
            old = self._drawn.get(key)
            if old is not None and old[0] == f:
                return False
        # this frame will paint: damage the status bar if it is not the status bar drawing itself
        if (self.status_zone_top is not None and not self._status_drawing
                and box[3] >= self.status_zone_top):
            self.status_valid = False
        # forget cached cells it paints over
        if cmd in (self.cmd_clear_screen, self.cmd_move_screen_area, self.cmd_show_image):
            self._drawn.clear()
        elif cmd == self.cmd_draw_text and key is None:
            pass   # transparent glyphs only add pixels; an identical opaque repaint would erase them
        else:
            fbox = own
            if cmd == self.cmd_draw_icon:   # unknown icon size: everything right of and below it
                fbox = (box[0], box[1], self.screen_width - 1, self.screen_height - 1)
            for k in [k for k, v in self._drawn.items() if k != key and self._overlap(v[1], fbox)]:
                del self._drawn[k]
        if key is not None:
            self._drawn[key] = (f, own)
        return True

    def invalidate(self):
        if getattr(self, "_drawn", None):
            self._drawn.clear()

    # thumbnails: one palette frame per colour, then bare fill frames. Set True if the panel
    # turns out not to keep the palette between commands (costs ~10 bytes more per rectangle).
    PALETTE_PER_RECT = False

    def _frame(self, *parts):
        b = bytearray(self.data_frame_head)
        for kind, v in parts:
            b += bytes([v]) if kind == "b" else int(v).to_bytes(2, "big")
        return bytes(b) + bytes(self.data_frame_tail)

    def fill_rects(self, color, boxes, bulk=False):
        """Fill many rectangles of one colour: palette once, then 0x5B frames.
        bulk=True queues them at low priority (sent only when nothing else is waiting)."""
        if not bulk or getattr(self, "reactor", None) is None or not hasattr(self, "_bulk"):
            first = True
            for x0, y0, x1, y1 in boxes:
                if first or self.PALETTE_PER_RECT:
                    self.set_palette(self.color_white, color)
                    first = False
                self.byte(self.cmd_fill_rectangle)
                self.word(x0)
                self.word(y0)
                self.word(x1)
                self.word(y1)
                self.send()
            return
        pal = self._frame(("b", self.cmd_set_palette), ("w", color), ("w", self.color_white))
        frames = []
        for x0, y0, x1, y1 in boxes:
            f = self._frame(("b", self.cmd_fill_rectangle), ("w", x0), ("w", y0), ("w", x1), ("w", y1))
            self._track(f)
            frames.append((pal + f) if self.PALETTE_PER_RECT else f)
        self._bulk.append([pal, frames])
        self._bulk_pal_ok = False if len(self._bulk) == 1 else self._bulk_pal_ok
        if not self._txq:
            self.reactor.update_timer(self._tx_timer, max(self.reactor.monotonic(), self._tx_next_ok))

    def cancel_bulk(self):
        if hasattr(self, "_bulk"):
            self._bulk = []
        if hasattr(self, "_nbulk"):
            self._nbulk = []

    def native_bulk(self, items, chunk=24):
        """Low-priority native drawing (thumbnails): small dips sent only when nothing else waits,
        cancelled with cancel_bulk(). Binary bulk made the NEXT page wait (fence) for the stock
        program to finish drawing it (print page ~210 ms instead of ~80)."""
        if getattr(self, "reactor", None) is None or not hasattr(self, "_txq"):
            return self.draw_pictures(items)
        for i in range(0, len(items), chunk):
            self._nbulk.append(list(items[i:i + chunk]))
        if not self._txq:
            self.reactor.update_timer(self._tx_timer, max(self.reactor.monotonic(), self._tx_next_ok))

    def send(self):
        """
        Sends the prepared data frame to the display according to the T5L_TA serial protocol.

        Sends the current contents of the data frame, followed by a predefined
        tail sequence. After sending, the data frame is reset to the head sequence.
        """
        frame = bytes(self.data_frame) + bytes(self.data_frame_tail)
        self.data_frame = self.data_frame_head
        self.last_sent = self._track(frame)
        if not self.last_sent:
            return
        if self.reactor is None:
            self._raw_write(frame)
            return
        self._txq += frame
        self._dip_open = False
        self._since_dip = getattr(self, "_since_dip", 0) + len(frame)
        if getattr(self, "reactor", None) is not None:
            self._bin_t = self.reactor.monotonic()
        if len(self._txq) == len(frame):
            # never sooner than one TX_PERIOD after the previous burst
            self.reactor.update_timer(self._tx_timer, max(self.reactor.monotonic(), self._tx_next_ok))

    # ---- stored pictures (custom tjc.tft) -------------------------------------------------------
    # The stock screen program only knows its own icon table, so pictures we add to the tft are
    # drawn with a short "native dip": exit the program's binary parser, run TJC's own
    # pic / xpic instruction (global picture index), then re-enter the parser (recmod=1).
    # Verified on the panel the very next binary frame is parsed normally.
    NATIVE_EXIT = b"DRAKJHSUYDGBNCJHGJKSHBDN\xff\xff\xff"
    NATIVE_END = b"\xff\xff\xff"
    XSTR_SHORT = 8          # <= this many characters: single xstr (solid background)
    NATIVE_BACK = b"recmod=1\xff\xff\xff"
    NATIVE_ACK_ON = b"bkcmd=0\xff\xff\xff"     # no per-command replies: one marker per dip instead
    HANDSHAKE = b"\xaa\x00\xcc\x33\xc3\x3c"    # stock program answers AA 00 "OK_V1.5" ... CC 33 C3 3C
    # panel time to decode + draw a stored picture (tuned on the panel; see DISPLAY_TX HOLD=)
    PIC_HOLD_PRE = 0.100         # before a dip, after binary frames (50 ms still lost frames)
    PIC_HOLD_PER_BYTE = 0.0005   # + per binary byte queued since the last dip (12 macro rows lost at 100 ms flat)
    PIC_HOLD_BASE = 0.010
    PIC_HOLD_FULL = 0.120        # seconds for a full 240x320 picture

    def draw_pictures(self, items, allow_merge=True):
        """items: [(index, x, y, w, h, crop)]; crop=None draws the whole picture at x,y,
        crop=(cx, cy) copies the w x h block at (cx, cy) of the picture to x,y (xpic).
        All in one dip."""
        merge = (allow_merge and getattr(self, "reactor", None) is not None and hasattr(self, "_txq") and self._tx_barriers
                 and self._tx_barriers[-1][0] == len(self._txq) and getattr(self, "_dip_open", False)
                 and self._txq.endswith(self.NATIVE_BACK))
        out = bytearray() if merge else bytearray(self.NATIVE_EXIT + self.NATIVE_ACK_ON)
        area = 0
        ncmd = len(items)
        if merge:
            mid = self._tx_barriers[-1][3]
        else:
            self._mark_id = (getattr(self, "_mark_id", 0) + 1) % 256
            mid = self._mark_id
        # the panel executes native commands in order: when it prints this marker back, every
        # command of the dip is done (late markers of other dips cannot be mistaken for it)
        mark = b"printh A5 %02X" % mid + self.NATIVE_END
        for it in items:
            if it[0] == "fill":                  # ("fill", x, y, w, h, color565)
                _, x, y, w, h, col = it
                out += b"fill %d,%d,%d,%d,%d" % (x, y, w, h, col) + self.NATIVE_END
                self._track_box((x, y, x + w - 1, y + h - 1))
                continue
            if it[0] == "line":                  # ("line", x0, y0, x1, y1, color565)
                _, x0, y0, x1, y1, col = it
                out += b"line %d,%d,%d,%d,%d" % (x0, y0, x1, y1, col) + self.NATIVE_END
                self._track_box((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
                continue
            if it[0] == "xstr":                  # ("xstr", x, y, w, h, font, fg, bg, xcen, text)
                _, x, y, w, h, fnt, fg, bg, xcen, t = it
                t = t.replace('"', "'").encode("latin-1", "replace")
                # the panel wraps/clips text inside a solid-background box ("CANCEL_PRINT"
                # in a 96-108 px box showed "CANCEL_P"): paint the background as its own fill,
                # then the text with no background (sta=3) in a box reaching the screen edge
                if len(t) <= self.XSTR_SHORT:
                    # short text (numbers, units): one command is cheaper than fill + text
                    out += b'xstr %d,%d,%d,%d,%d,%d,%d,%d,1,1,"%s"' % (x, y, w, h, fnt, fg, bg, xcen, t) + self.NATIVE_END
                    self._track_box((x, y, x + w - 1, y + h - 1))
                    continue
                out += b"fill %d,%d,%d,%d,%d" % (x, y, w, h, bg) + self.NATIVE_END
                if xcen == 0:
                    bw = max(w, 240 - x)
                    out += b'xstr %d,%d,%d,%d,%d,%d,%d,0,1,3,"%s"' % (x, y, bw, h, fnt, fg, bg, t) + self.NATIVE_END
                else:
                    out += b'xstr %d,%d,%d,%d,%d,%d,%d,%d,1,3,"%s"' % (x, y, w, h, fnt, fg, bg, xcen, t) + self.NATIVE_END
                self._track_box((x, y, x + w - 1, y + h - 1))
                continue
            idx, x, y, w, h, crop = it
            area += w * h
            if crop is None:
                out += b"pic %d,%d,%d" % (x, y, idx)
            else:
                out += b"xpic %d,%d,%d,%d,%d,%d,%d" % (x, y, w, h, crop[0], crop[1], idx)
            out += self.NATIVE_END
            self._track_box((x, y, x + w - 1, y + h - 1))
        out += mark + self.NATIVE_BACK
        self.last_sent = True
        if getattr(self, "reactor", None) is None or not hasattr(self, "_txq"):
            self._raw_write(bytes(out))
            return
        was_empty = not self._txq
        if merge:
            # the previous dip is still queued and nothing followed it: extend it (one mode switch)
            del self._txq[-(len(self.NATIVE_BACK) + len(mark)):]
            self._txq += out
            self._tx_barriers[-1][0] = len(self._txq)
            self._tx_barriers[-1][1] += self.PIC_HOLD_FULL * area / 76800.0
            self._tx_barriers[-1][4] += ncmd
            self._tx_barriers[-1][1] = self._dip_timeout(self._tx_barriers[-1][4], self._tx_barriers[-1][5] + area)
            self._tx_barriers[-1][5] += area
            self._dip_open = True
            return
        if self._txq and not self._tx_barriers and any(
                it[0] not in ("fill", "xstr", "line") and it[1] == 0 and it[2] == 0 and it[3] >= 240
                and it[4] >= 320 and it[5] is None for it in items):
            # a full-screen picture is next: queued drawing frames (the page being left) would be
            # painted over at once, and waiting for the panel to draw them cost ~0.15 s per page
            # change. Keep only frames that do not draw (backlight, handshake, palette).
            tail = bytes(self.data_frame_tail); keep = bytearray()
            for f in bytes(self._txq).split(tail):
                if len(f) >= 2 and f[0] == 0xAA and f[1] in (self.cmd_backlight_brightness, self.cmd_handshake, self.cmd_set_palette):
                    keep += f + tail
            self._txq[:] = keep
            self._since_dip = 0
        # fence also when binary frames went out RECENTLY (not only when still queued): the stock
        # program may still be drawing them, and the parse exit drops what it has not read
        # (preview values lost when a thumbnail chunk followed them)
        recent_bin = getattr(self, "_since_dip", 0) > 0 and getattr(self, "reactor", None) is not None \
            and self.reactor.monotonic() - getattr(self, "_bin_t", -9) < 0.5
        if self._txq or getattr(self, "_bulk_since_dip", False) or recent_bin:
            # binary frames queued or just sent (background bulk too): the parse exit drops what
            # the stock program has not read yet, so fence first
            # exit (it drops its unread buffer on the mode switch; seen on the panel)
            # the panel draws text slower than the link delivers it: wait in proportion
            # fence: the stock program answers a handshake only after everything before it, so
            # its reply says the binary frames are drawn (the guessed hold is now the timeout)
            self._txq += self.HANDSHAKE
            self._tx_barriers.append([len(self._txq), max(0.25, self.PIC_HOLD_PRE + self.PIC_HOLD_PER_BYTE *
                                      min(getattr(self, "_since_dip", 0) + 600, len(self._txq) + 600)), "dwin", 1])
            self._bulk_since_dip = False
        self._since_dip = 0
        self._txq += out
        # released by the panel's replies (bkcmd + each command + recmod); the hold is the timeout
        self._tx_barriers.append([len(self._txq), self._dip_timeout(ncmd, area), "mark", mid, ncmd, area])
        self._dip_open = True
        if was_empty:      # (a fence may have been put in front of the dip: not len(txq) == len(out))
            self.reactor.update_timer(self._tx_timer, max(self.reactor.monotonic(), self._tx_next_ok))

    def _track_box(self, box):
        """Redraw-cache / status-bar bookkeeping for an area painted outside binary frames."""
        if (self.status_zone_top is not None and not getattr(self, "_status_drawing", False)
                and box[3] >= self.status_zone_top):
            self.status_valid = False
        drawn = getattr(self, "_drawn", None)
        if drawn:
            for k in [k for k, v in drawn.items() if self._overlap(v[1], box)]:
                del drawn[k]

    def handshake(self):
        """
        Perform a handshake with the display.

        :return: True if handshake is successful, otherwise False.
        :rtype: bool
        """
        # Send the initiation byte (0x00)
        self.byte(self.cmd_handshake)
        self.send()
        time.sleep(0.1)

        return True

    def set_backlight_brightness(self, brightness):
        """
        Set the backlight luminance.

        :param luminance: Luminance level (0x00-0x40).
        :type luminance: int
        """
        self.byte(self.cmd_backlight_brightness)
        self.byte(min(brightness, 0x40))
        self.send()

    def set_palette(self, background_color=color_black, foreground_color=color_white):
        """
        Set the palette colors for drawing functions.

        :param bg_color: Background color.
        :type bg_color: int
        :param front_color: Foreground (text) color.
        :type front_color: int
        """
        self.byte(self.cmd_set_palette)
        self.word(foreground_color)
        self.word(background_color)
        self.send()

    def clear_screen(self, color=color_black):
        """
        Clear the screen with a specified color.

        :param color: Background color.
        :type color: int
        """
        self.set_palette(color)
        self.byte(self.cmd_clear_screen)
        self.send()

    def draw_point(self, color, x, y):
        """
        Draw a point on the screen.

        :param Color: Color of the point.
        :type Color: int
        :param x: X-coordinate of the point.
        :type x: int
        :param y: Y-coordinate of the point.
        :type y: int
        """
        self.set_palette(self.color_white, color)
        self.byte(self.cmd_draw_line)
        self.word(int(x))
        self.word(int(y))
        self.send()

    def draw_line(self, color, x_start, y_start, x_end, y_end):
        """
        Draw a line segment on the screen.

        :param color: Line segment color.
        :type color: int
        :param x_start: X-coordinate of the starting point.
        :type x_start: int
        :param y_start: Y-coordinate of the starting point.
        :type y_start: int
        :param x_end: X-coordinate of the ending point.
        :type x_end: int
        :param y_end: Y-coordinate of the ending point.
        :type y_end: int
        """
        self.set_palette(self.color_white, color)
        self.byte(self.cmd_draw_line)
        self.word(x_start)
        self.word(y_start)
        self.word(x_end)
        self.word(y_end)
        self.send()

    def draw_rectangle(self, mode, color, x_start, y_start, x_end, y_end):
        """
        Draw a rectangle on the screen.

        :param mode: 0=frame, 1=fill, 2=XOR fill.
        :type mode: int
        :param color: Rectangle color.
        :type color: int
        :param x_start: X-coordinate of the upper-left point.
        :type x_start: int
        :param y_start: Y-coordinate of the upper-left point.
        :type y_start: int
        :param x_end: X-coordinate of the lower-right point.
        :type x_end: int
        :param y_end: Y-coordinate of the lower-right point.
        :type y_end: int
        """
        self.set_palette(self.color_white, color)
        mode_to_command = {
            0: self.cmd_draw_rectangle,
            1: self.cmd_fill_rectangle,
            2: self.cmd_reverse_color_area,
        }
        command = mode_to_command.get(mode, 0)
        self.byte(command)
        self.word(x_start)
        self.word(y_start)
        self.word(x_end)
        self.word(y_end)
        self.send()

    def draw_circle(self, color, x_center, y_center, r):
        """
        Draw a circle on the screen using the draw points method.

        :param Color: Circle color.
        :type Color: int
        :param x_center: X-coordinate of the center of the circle.
        :type x_center: int
        :param y_center: Y-coordinate of the center of the circle.
        :type y_center: int
        :param r: Circle radius.
        :type r: int
        """
        b = 0
        a = 0
        while a <= b:
            b = math.sqrt(r * r - a * a)
            while a == 0:
                b = b - 1
                break
            self.draw_point(
                color, 1, 1, x_center + a, y_center + b
            )  # Draw some sector 1
            self.draw_point(
                color, 1, 1, x_center + b, y_center + a
            )  # Draw some sector 2
            self.draw_point(
                color, 1, 1, x_center + b, y_center - a
            )  # Draw some sector 3
            self.draw_point(
                color, 1, 1, x_center + a, y_center - b
            )  # Draw some sector 4

            self.draw_point(
                color, 1, 1, x_center - a, y_center - b
            )  # Draw some sector 5
            self.draw_point(
                color, 1, 1, x_center - b, y_center - a
            )  # Draw some sector 6
            self.draw_point(
                color, 1, 1, x_center - b, y_center + a
            )  # Draw some sector 7
            self.draw_point(
                color, 1, 1, x_center - a, y_center + b
            )  # Draw some sector 8
            a += 1

    def fill_circle(self, font_color, x_center, y_center, r):
        """
        Fill a circle with a color.

        :param font_color: Fill color.
        :type font_color: int
        :param x_center: X-coordinate of the center of the circle.
        :type x_center: int
        :param y_center: Y-coordinate of the center of the circle.
        :type y_center: int
        :param r: Circle radius.
        :type r: int
        """
        b = 0
        for i in range(r, 0, -1):
            a = 0
            while a <= b:
                b = math.sqrt(i * i - a * a)
                while a == 0:
                    b = b - 1
                    break
                self.draw_point(
                    font_color, 2, 2, x_center + a, y_center + b
                )  # Draw some sector 1
                self.draw_point(
                    font_color, 2, 2, x_center + b, y_center + a
                )  # raw some sector 2
                self.draw_point(
                    font_color, 2, 2, x_center + b, y_center - a
                )  # Draw some sector 3
                self.draw_point(
                    font_color, 2, 2, x_center + a, y_center - b
                )  # Draw some sector 4

                self.draw_point(
                    font_color, 2, 2, x_center - a, y_center - b
                )  # Draw some sector 5
                self.draw_point(
                    font_color, 2, 2, x_center - b, y_center - a
                )  # Draw some sector 6
                self.draw_point(
                    font_color, 2, 2, x_center - b, y_center + a
                )  # Draw some sector 7
                self.draw_point(
                    font_color, 2, 2, x_center - a, y_center + b
                )  # Draw some sector 8
                a = a + 2

    def draw_string(
        self, show_background, size, font_color, background_color, x, y, string
    ):
        """
        Draw a string on the screen.

        :param show_background: True to display the background color, False to not display the background color.
        :type show_background: bool
        :param size: Font size.
        :type size: int
        :param font_color: Character color.
        :type font_color: int
        :param background_color: Background color.
        :type background_color: int
        :param x: X-coordinate of the upper-left point.
        :type x: int
        :param y: Y-coordinate of the upper-left point.
        :type y: int
        :param string: The string to be drawn.
        :type string: str
        """
        self.byte(self.cmd_draw_text)
        self.word(x)
        self.word(y)
        self.byte(0x00)  # font
        self.byte(0x02 | (show_background * 0x40))  # mode (bshow)
        self.byte(size)  # size
        self.word(font_color)
        self.word(background_color)
        self.string(string[:40])
        self.send()

    def draw_string_centered(
        self, show_background, size, font_color, background_color, char_width, char_height, x, y, string
    ):
        """
        Draw a string centered on the screen.

        :param show_background: True to display the background color, False to not display the background color.
        :type show_background: bool
        :param size: Font size.
        :type size: int
        :param font_color: Character color.
        :type font_color: int
        :param background_color: Background color.
        :type background_color: int
        :param char_width: Width of the characters.
        :type char_width: int
        :param char_height: Height of the characters.
        :type char_height: int
        :param x: X-coordinate of the upper-left point.
        :type x: int
        :param y: Y-coordinate of the upper-left point.
        :type y: int
        :param string: The string to be drawn.
        :type string: str
        """
        self.draw_string(
            show_background,
            size,
            font_color,
            background_color,
            int(x - (len(string) * char_width) / 2.0),
            int(y - char_height / 2.0),
            string
        )

    def draw_int_value(
        self,
        show_background,
        zeroFill,
        zeroMode,
        font_size,
        color,
        background_color,
        iNum,
        x,
        y,
        value,
    ):
        """
        Draw a positive integer value on the screen.

        :param show_background: True to display the background color, False to not display the background color.
        :type show_background: bool
        :param zeroFill: True to zero fill, False for no zero fill.
        :type zeroFill: bool
        :param zeroMode: 1 for leading 0 displayed as 0, 0 for leading 0 displayed as a space.
        :type zeroMode: int
        :param font_size: Font size.
        :type font_size: int
        :param color: Character color.
        :type color: int
        :param background_color: Background color.
        :type background_color: int
        :param iNum: Number of digits.
        :type iNum: int
        :param x: X-coordinate of the upper-left point.
        :type x: int
        :param y: Y-coordinate of the upper-left point.
        :type y: int
        :param value: Integer value.
        :type value: int
        """
        self.byte(0x14)
        # Bit 7: bshow
        # Bit 6: 1 = signed; 0 = unsigned number;
        # Bit 5: zeroFill
        # Bit 4: zeroMode
        # Bit 3-0: size
        self.byte(
            (show_background * 0x80)
            | (0 * 0x40)
            | (zeroFill * 0x20)
            | (zeroMode * 0x10)
            | font_size
        )
        self.word(color)
        self.word(background_color)
        self.byte(iNum)
        self.byte(0)  # fNum
        self.word(x)
        self.word(y)
        self.double_64(value)
        self.send()

    def draw_float_value(
        self,
        show_background,
        zeroFill,
        zeroMode,
        size,
        color,
        background_color,
        iNum,
        fNum,
        x,
        y,
        value,
    ):
        """
        Draw a floating point number on the screen.

        :param show_background: True to display the background color, False to not display the background color.
        :type show_background: bool
        :param zeroFill: True to zero fill, False for no zero fill.
        :type zeroFill: bool
        :param zeroMode: 1 for leading 0 displayed as 0, 0 for leading 0 displayed as a space.
        :type zeroMode: int
        :param size: Font size.
        :type size: int
        :param color: Character color.
        :type color: int
        :param background_color: Background color.
        :type background_color: int
        :param iNum: Number of whole digits.
        :type iNum: int
        :param fNum: Number of decimal digits.
        :type fNum: int
        :param x: X-coordinate of the upper-left point.
        :type x: int
        :param y: Y-coordinate of the upper-left point.
        :type y: int
        :param value: Float value.
        :type value: float
        """
        self.byte(self.cmd_draw_value)
        # Bit 7: bshow
        # Bit 6: 1 = signed; 0 = unsigned number;
        # Bit 5: zeroFill
        # Bit 4: zeroMode
        # Bit 3-0: size
        self.byte(
            (show_background * 0x80)
            | (0 * 0x40)
            | (zeroFill * 0x20)
            | (zeroMode * 0x10)
            | size
        )
        self.word(color)
        self.word(background_color)
        self.byte(iNum)
        self.byte(fNum)
        self.word(x)
        self.word(y)
        self.long(value)
        self.send()

    def draw_signed_float(
        self, show_background, size, color, background_color, iNum, fNum, x, y, value
    ):
        """
        Draw a signed floating-point number on the screen.

        :param size: Font size.
        :type size: int
        :param background_color: Background color.
        :type background_color: int
        :param iNum: Number of whole digits.
        :type iNum: int
        :param fNum: Number of decimal digits.
        :type fNum: int
        :param x: X-coordinate of the upper-left corner.
        :type x: int
        :param y: Y-coordinate of the upper-left corner.
        :type y: int
        :param value: Floating-point value to be displayed.
        :type value: float
        """
        if value < 0:
            self.draw_string(
                show_background, size, color, background_color, x - 6, y - 3, "-"
            )
            self.draw_float_value(
                show_background,
                False,
                0,
                size,
                color,
                background_color,
                iNum,
                fNum,
                x,
                y,
                -value,
            )
        else:
            self.draw_string(
                show_background, size, color, background_color, x - 6, y - 3, " "
            )
            self.draw_float_value(
                show_background,
                False,
                0,
                size,
                color,
                background_color,
                iNum,
                fNum,
                x,
                y,
                value,
            )

    def draw_icon(self, show_background, libID, picID, x, y):
        """
        Draw an icon on the screen.

        :param show_background: True to display the background color, False to not display the background color.
        :type show_background: bool
        :param libID: Icon library ID.
        :type libID: int
        :param picID: Icon ID.
        :type picID: int
        :param x: X-coordinate of the upper-left corner.
        :type x: int
        :param y: Y-coordinate of the upper-left corner.
        :type y: int
        """
        if x > self.screen_width - 1:
            x = self.screen_width - 1
        if y > self.screen_height - 1:
            y = self.screen_height - 1
        self.byte(self.cmd_draw_icon)
        self.word(x)
        self.word(y)
        self.byte(libID)
        self.byte(show_background * 0x01)
        self.word(picID)
        self.send()

    def draw_image(self, id=1):
        """
        Draw a JPG image on the screen and cache it in the virtual display area.

        :param id: Picture ID.
        :type id: int
        """
        self.byte(self.cmd_show_image)
        self.byte(id)
        self.send()

    def move_screen_area(
        self, direction, offset, background_color, x_start, y_start, x_end, y_end
    ):
        """
        Copy an area from the virtual display area to the current screen.

        :param direction: Direction ( 0 = ,1 =, 0x02= top, 0x03 = down)
        :type direction: int
        :param offset: How many pixels the copied area is going to be moved.
        :type offset: int
        :param offset: Color of background (to fill the previously moved area?).
        :type offset: int
        :param x_start: X-coordinate of the upper-left corner of the virtual area.
        :type x_start: int
        :param y_start: Y-coordinate of the upper-left corner of the virtual area.
        :type y_start: int
        :param x_end: X-coordinate of the lower-right corner of the virtual area.
        :type x_end: int
        :param y_end: Y-coordinate of the lower-right corner of the virtual area.
        :type y_end: int
        """
        self.byte(self.cmd_move_screen_area)
        self.byte(0x80 | direction)
        self.word(offset)
        self.word(background_color)
        self.word(x_start)
        self.word(y_start)
        self.word(x_end)
        self.word(y_end)
        self.send()

"""Start-up link speed negotiation (fl_baud_check) across simulated Klipper restarts."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extras.e3v3se_display as D

class Reactor:
    NEVER = 9e99
    def monotonic(s): return 0.0
    def pause(s, t): pass

class LCD:
    NATIVE_END = b"<end>"; NATIVE_BACK = b"<back>"; HANDSHAKE = b"<hs>"; NATIVE_EXIT = b"<exit>"
    TX_BUDGET = 110; TX_BUDGET_FAST = 190
    def __init__(s, panel, link):
        s.panel, s.link = panel, link; s._txq = bytearray(); s.serial = object(); s.dwin_last = None
    def cancel_bulk(s): pass
    def _raw_write(s, b):
        if s.panel["alive"] and s.panel["baud"] == s.link:
            if b == s.HANDSHAKE:
                s.dwin_last = b"OK"
            m = re.search(rb"baud=(\d+)", b)
            if m:
                s.panel["baud"] = int(m.group(1))

class SV:
    def __init__(s, v): s.allVariables = v

class Printer:
    def __init__(s, sv): s.sv = sv
    def lookup_object(s, name, default=None):
        if name == "save_variables":
            if s.sv is None:
                raise KeyError(name)
            return s.sv
        raise KeyError(name)

def run(panel, sv_vars, fast=230400, max_starts=8, power_loss=False):
    starts, restarts = 0, 0
    while starts < max_starts:
        starts += 1
        d = D.E3v3seDisplay.__new__(D.E3v3seDisplay)
        d.reactor = Reactor(); d.printer = Printer(None if sv_vars is None else SV(sv_vars))
        d.fast_baud = fast if sv_vars is not None else 115200
        d.link_baud = int((sv_vars or {}).get("display_baud", 115200))
        d.lcd = LCD(panel, d.link_baud); d._next_baud = None; d._power_loss = power_loss and starts == 1
        cmds = []
        d.fl_run_gcode = lambda g: cmds.extend(g.split("\n"))
        t = d.fl_baud_check(1.0)
        while t < Reactor.NEVER:
            t = d.fl_baud_check(t)
        restart = False
        for c in cmds:
            m = re.match(r"SAVE_VARIABLE VARIABLE=(\w+) VALUE=(\d+)", c)
            if m:
                if sv_vars is None:
                    raise AssertionError("SAVE_VARIABLE without [save_variables]")
                sv_vars[m.group(1)] = int(m.group(2))
            elif c == "RESTART":
                restart = True
        if not restart:
            return {"starts": starts, "restarts": restarts, "link": d.link_baud, "answers": d.lcd.dwin_last is not None,
                    "stored": (sv_vars or {}).get("display_baud")}
        restarts += 1
    raise AssertionError("restart loop: %d starts" % starts)

fails = 0
def check(name, res, **want):
    global fails
    bad = {k: (res[k], v) for k, v in want.items() if res[k] != v}
    print("%-46s %s %s" % (name, "OK  " if not bad else "FAIL", res if bad else ""))
    fails += bool(bad)

check("alive at 115200 -> moves to 230400", run({"alive": True, "baud": 115200}, {}), link=230400, answers=True, restarts=1)
check("stored 230400, panel rebooted to 115200", run({"alive": True, "baud": 115200}, {"display_baud": 230400}), answers=True, link=230400)
check("already at 230400", run({"alive": True, "baud": 230400}, {"display_baud": 230400}), answers=True, restarts=0)
r = run({"alive": False, "baud": 115200}, {})
check("silent panel: bounded restarts", r, restarts=3)
check("silent panel: next start at 115200", run({"alive": False, "baud": 115200}, {"display_baud": r["stored"] or 115200, "display_baud_tries": 3}), restarts=0, link=115200)
check("silent panel, stored 230400 after give-up", {"stored": r["stored"]}, stored=115200)
check("no save_variables, alive: no restart", run({"alive": True, "baud": 115200}, None), restarts=0, answers=True)
check("no save_variables, silent: no restart", run({"alive": False, "baud": 115200}, None), restarts=0)
check("fast_baud off, panel at 230400: back to 115200", run({"alive": True, "baud": 230400}, {"display_baud": 230400}, fast=115200), link=115200, answers=True)
check("given up, panel back, plain restart: stays", run({"alive": True, "baud": 115200}, {"display_baud": 115200, "display_baud_tries": 3}), restarts=0, link=115200)
check("given up, panel back, power cycle: moves", run({"alive": True, "baud": 115200}, {"display_baud": 115200, "display_baud_tries": 3}, power_loss=True), link=230400, answers=True)
check("dead panel, power cycle: bounded again", run({"alive": False, "baud": 115200}, {"display_baud": 115200, "display_baud_tries": 3}, power_loss=True), restarts=3)
check("flash hold: stays at 115200", run({"alive": True, "baud": 115200}, {"display_baud": 115200, "display_baud_hold": 1}), restarts=0, link=115200, answers=True)
check("flash hold released: moves", run({"alive": True, "baud": 115200}, {"display_baud": 115200, "display_baud_hold": 0}), link=230400, restarts=1)
print("%d failed" % fails)
sys.exit(1 if fails else 0)

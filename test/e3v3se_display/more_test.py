# "More" hub behaviour: exactly which G-code / Moonraker call each knob action sends, what is
# refused, and where Back goes. Run: python3 harness/more_test.py  (E3_CUSTOM=en|ar too)
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import difftest as DT

p, d, painter, rec = DT.build(False)
posts = []
def fakehttp(method, path, params=None):
    if method == "POST":
        posts.append((path, params)); return {}
    if path == "/machine/timelapse/settings": return {"enabled": True, "mode": "hyperlapse"}
    if path == "/machine/timelapse/lastframeinfo": return {"count": 7}
    if path == "/server/history/list": return {"jobs": [{"filename": "a.gcode", "status": "completed"}]}
    return {}
d.moon.http = fakehttp
d._fl_lang_chosen = True          # first-start mode: behave as if the language was already chosen
fails = []
def check(name, cond):
    print(("OK   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)
def drain():
    p.reactor.run(0.5)
    for _ in range(400):
        if not d.lcd._txq and not d.lcd._bulk and not getattr(d.lcd, '_nbulk', None): break
        p.reactor.run(0.02)
def key(k, n=1):
    for _ in range(n):
        p.reactor.t += 1; d.key_event(k, p.reactor.t)
    drain()
def sent(): return list(p.gcode.sent)
def goto_row(k):
    rows = d.mp_rows(); i = [r["k"] for r in rows].index(k)
    key("up", 30); key("down", i)

d.Goto_MainMenu(); drain()
key("down", 4); key("click")
check("home row 5 opens the hub", d.checkkey == d.MorePage and d.mp_page == "hub")
key("click")
check("hub Back -> home", d.checkkey == d.MainMenu)
key("click")
check("hub again", d.mp_page == "hub")

# fans: edit part fan to 50 % -> M106 S128, only on the second click
goto_row("fans"); key("click"); check("fans page", d.mp_page == "fans")
goto_row("partfan"); n0 = len(sent()); key("click"); key("down", 10)
check("editing sends nothing yet", len(sent()) == n0)
key("click"); check("part fan 50% -> M106 S128", sent()[-1:] == ["M106 S128"])
key("up", 5); key("click"); check("Back from fans -> hub on the Fans row", d.mp_page == "hub" and d.mp_rows()[d.mp_sel]["k"] == "fans")

# tuning: flow +3 -> M221 S103; pressure advance +2 steps
goto_row("tuning"); key("click")
goto_row("flow"); key("click"); key("down", 3); key("click")
check("flow 103% -> M221 S103", sent()[-1:] == ["M221 S103"])
goto_row("pa"); key("click"); key("down", 2); key("click")
check("pressure advance -> SET_PRESSURE_ADVANCE ADVANCE=0.010", sent()[-1:] == ["SET_PRESSURE_ADVANCE ADVANCE=0.010"])
goto_row("rlen"); key("click"); key("up", 2); key("click")
check("retract length 0.70", sent()[-1:] == ["SET_RETRACTION RETRACT_LENGTH=0.70"])
goto_row("back"); key("click")

# mesh: calibrate needs two presses; refused while printing
goto_row("mesh"); key("click")
goto_row("calibrate"); n0 = len(sent()); key("click")
check("calibrate first press only arms", len(sent()) == n0 and d.mp_armed and d.mp_armed[0] == "calibrate")
key("click"); check("calibrate second press -> BED_MESH_FULL", sent()[-1:] == ["BED_MESH_FULL"])
DT.apply(p, d, ("print", "start")); drain()
if d.checkkey != d.MorePage:
    d.Goto_More("mesh"); drain()
goto_row("calibrate"); n0 = len(sent()); key("click"); key("click")
check("calibrate refused while printing (nothing sent)", len(sent()) == n0 and d.mp_note.get("calibrate", ("",))[0] == "busy")
goto_row("loadmesh"); n0 = len(sent()); key("click")
check("load mesh refused while printing", len(sent()) == n0)
DT.apply(p, d, ("print", "cancel")); drain()

# system: beep immediate, firmware restart double press
d.Goto_More("system"); drain()
goto_row("beep"); key("click"); check("beep -> BEEP at once", sent()[-1:] == ["BEEP"])
goto_row("fwrestart"); n0 = len(sent()); key("click")
check("firmware restart first press only arms", len(sent()) == n0)
key("down"); key("up"); n0 = len(sent()); key("click")
check("moving away disarms (press after returning only re-arms)", len(sent()) == n0)

# timelapse: toggles go to Moonraker
d.Goto_More("timelapse"); drain()
goto_row("tl_on"); key("click")
check("timelapse toggle -> POST enabled=false", posts[-1:] == [("/machine/timelapse/settings", {"enabled": "false"})])
goto_row("tl_mode"); key("click")
check("mode toggle -> layermacro", posts[-1:] == [("/machine/timelapse/settings", {"mode": "layermacro"})])

# history / console / macros round trip
d.Goto_More("history"); drain()
check("history rows loaded", any(r["kind"] == "job" for r in d.mp_rows()))
d.Goto_More("console"); drain(); key("click")
check("console press -> hub", d.mp_page == "hub" and d.checkkey == d.MorePage)
goto_row("macros"); key("click"); check("macros from hub", d.checkkey == d.MacrosPage)
key("up", 40); key("click"); check("macros Back -> hub", d.checkkey == d.MorePage and d.mp_page == "hub")
print("%d failed" % len(fails))
sys.exit(1 if fails else 0)

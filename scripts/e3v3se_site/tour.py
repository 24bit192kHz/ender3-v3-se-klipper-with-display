#!/usr/bin/env python3
"""Demo GIF of the screen, rendered from the real driver output (no camera).

The display driver runs against the pixel model of the panel in test/e3v3se_display: every byte
it would send is decoded into pixels, stored pictures come from the built screen file. A fake
printer supplies a print in progress. Stock icons are not modelled, so the tour stays on the
redesigned pages.

usage: E3V3SE_PICS=<pictures of the build> E3_TFTLANG=<language> tour.py LANG OUT.gif
  LANG = en (English tour) or the screen file's second language (ar, de, ...)
"""
import os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "..", "..", "test", "e3v3se_display")
sys.path.insert(0, TESTS)
os.environ.setdefault("E3_CUSTOM", "en")
from PIL import Image, ImageDraw
import difftest as DT
import fake

SCALE, FPS = 2.25, 25          # 240x320 -> 540x720 (720p tall), 25 fps timing


def thumbnail(path):
    """A small rendered part for the preview card (a stepped tower, slicer-thumbnail style)."""
    im = Image.new("RGBA", (96, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, (w, h) in enumerate(((70, 14), (56, 14), (42, 14), (28, 14))):
        x0, y0 = 48 - w // 2, 80 - (i + 1) * 15
        d.polygon([(x0, y0 + 6), (x0 + w // 2, y0), (x0 + w, y0 + 6), (x0 + w // 2, y0 + 12)], fill=(255, 166, 77))
        d.rectangle([x0, y0 + 6, x0 + w // 2, y0 + 6 + h], fill=(214, 120, 40))
        d.rectangle([x0 + w // 2, y0 + 6, x0 + w, y0 + 6 + h], fill=(240, 140, 55))
    im.save(path)


def main():
    lang, out = sys.argv[1], sys.argv[2]
    gdir = tempfile.mkdtemp(prefix="e3tour-")
    os.makedirs(os.path.join(gdir, ".thumbs"))
    thumbnail(os.path.join(gdir, ".thumbs", "demo_tower_PLA_1h28m-96x96.png"))
    open(os.path.join(gdir, "demo_tower_PLA_1h28m.gcode"), "w").write(";demo\n")
    meta = {"estimated_time": 5301, "filament_total": 4276.8, "filament_weight_total": 12.6, "layer_height": 0.2,
            "object_height": 24.0, "slicer": "OrcaSlicer",
            "thumbnails": [{"width": 96, "height": 96, "relative_path": ".thumbs/demo_tower_PLA_1h28m-96x96.png"}]}
    fake.FAKE_META["demo_tower_PLA_1h28m.gcode"] = meta
    fake.GC_DIR = gdir                             # the harness looks for thumbnails here

    p, d, painter, rec = DT.build(False)
    d.rd_job.fetch_metadata = lambda fn: meta
    d.rd_job.gcode_dir_fn = lambda: gdir
    d.rd_job.fetch_last_job = lambda: {"filename": "demo_tower_PLA_1h28m.gcode", "status": "completed", "print_duration": 5240}
    d.moon.http = lambda m, path, params=None: ({"enabled": True, "mode": "hyperlapse"} if "settings" in path else
        {"count": 214} if "frame" in path else
        {"jobs": [{"filename": n, "status": s, "print_duration": t} for n, s, t in (
            ("demo_tower_PLA_1h28m.gcode", "completed", 5240), ("bracket_PETG_2h05m.gcode", "completed", 7480),
            ("calibration_cube_PLA_22m.gcode", "cancelled", 610), ("hinge_PLA_41m.gcode", "completed", 2460))]})
    if lang != "en":
        d.fl_set_language("ar", save=False)        # the screen file's second-language slot

    frames = []

    def drain():
        import time
        for _ in range(8):                 # thumbnails and job data load in driver threads
            p.reactor.run(0.1); time.sleep(0.05)
        p.reactor.run(0.5)
        for _ in range(2000):
            if not d.lcd._txq and not d.lcd._bulk and not getattr(d.lcd, "_nbulk", None):
                break
            p.reactor.run(0.02)
        p.reactor.run(0.3)

    def shot(seconds):
        frames.append((painter.img.copy(), int(seconds * 1000)))

    def printing():
        o = p.objs
        o["print_stats"].st.update(state="printing", filename="demo_tower_PLA_1h28m.gcode", print_duration=2412)
        o["virtual_sdcard"].st.update(is_active=True, progress=0.42, file_path="/gcodes/demo_tower_PLA_1h28m.gcode")
        o["extruder"].st.update(temperature=209.6, target=210); o["heater_bed"].st.update(temperature=60.1, target=60)
        o["fan"].st["speed"] = 0.8
        o["toolhead"].st.update(homed_axes="xyz", position=[112.4, 98.1, 10.2, 0])
        o["gcode_move"].st["homing_origin"] = [0, 0, 0, 0]
        p.reactor.run(2.5); drain()

    d.Goto_MainMenu(); drain(); d.lcd.invalidate(); d.Goto_MainMenu(); drain(); shot(1.8)
    d.pd.selectedFile = "demo_tower_PLA_1h28m.gcode"
    d.checkkey = d.print_preview; d.select_confirm.now, d.select_cancel.now = 0, 1
    d.lcd.invalidate(); d.Draw_Print_Preview(); drain(); shot(2.2)
    printing()
    d.lcd.invalidate(); d.Goto_PrintProcess(); drain(); shot(2.4)
    d.Goto_Objects(); drain(); shot(2.0)
    for sub, t in (("hub", 1.6), ("mesh", 2.4), ("tuning", 1.6), ("timelapse", 1.6), ("system", 1.6)):
        d.Goto_More(sub); drain(); shot(t)
    d.lcd.invalidate(); d.Goto_MainMenu(); drain(); shot(2.2)

    size = (int(240 * SCALE), int(320 * SCALE))
    imgs = [im.resize(size, Image.LANCZOS).convert("P", palette=Image.ADAPTIVE, colors=128) for im, _ in frames]
    step = 1000 // FPS
    durs = [max(step, ms // step * step) for _, ms in frames]
    imgs[0].save(out, save_all=True, append_images=imgs[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(out, len(imgs), "screens", os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()

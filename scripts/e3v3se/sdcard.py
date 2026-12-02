#!/usr/bin/env python3
"""Files on the printer's microSD card through Klipper firmware (no card removal).

usage: sdcard.py PORT ls | put LOCAL NAME | rm NAME | rmbin [+ more steps ...]
  e.g. sdcard.py PORT rm OLD.BIN + put klipper.bin NEW.BIN + ls   (one board reset for all steps)
Ender 3 V3 SE C13 (STM32F103). Stop the klipper service first. The board is reset at the end;
Creality's bootloader then flashes any .bin in the root whose name differs from the last one.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "spi_flash"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "klippy"))
import logging
logging.disable(logging.CRITICAL)
import reactor
import board_defs, spi_flash


def main():
    port = sys.argv[1]
    steps, cur = [], []
    for w in sys.argv[2:]:
        if w == "+":
            steps.append(cur); cur = []
        else:
            cur.append(w)
    steps.append(cur)
    cfg = dict(board_defs.lookup_board("creality-v4.2.2"))
    tty, dev = spi_flash.translate_serial_to_tty(port)
    result = {}

    def task(eventtime):
        mc = flasher.mcu_conn
        mc.connect()
        if mc.check_need_restart():
            mc.reset()
            result["restart"] = True
            flasher.task_complete = True
            return
        mc.configure_mcu(printfunc=lambda *a: None)
        fs = mc.fatfs
        try:
            for cmd, *args in steps:
                if cmd == "ls":
                    for f in fs.list_sd_directory(""):
                        print("%10d  %s" % (f.get("size", 0), f["name"].decode()))
                elif cmd == "put":
                    with open(args[0], "rb") as src, fs.open_file(args[1], "wb") as dst:
                        while True:
                            chunk = src.read(4096)       # the C helper takes at most 64 KiB per call
                            if not chunk:
                                break
                            dst.write(chunk)
                    print("written", args[1], os.path.getsize(args[0]))
                elif cmd == "rmbin":          # every .bin in the root: the bootloader then sees only the new one
                    for f in fs.list_sd_directory(""):
                        n = f["name"].decode()
                        if n.lower().endswith(".bin"):
                            fs.remove_item(n)
                            print("removed", n)
                elif cmd == "rm":
                    fs.remove_item(args[0])
                    print("removed", args[0])
                else:
                    print("unknown step", cmd)
                    break
        finally:
            mc.reset()
        flasher.task_complete = True

    class Args(dict):
        pass
    a = Args(cfg, device=port, baud=250000, klipper_bin_path=__file__, klipper_dict_path=None,
             fast_spi=False, verify_only=False)
    flasher = spi_flash.SPIFlash(a)
    flasher.run_reactor_task(task)
    if result.get("restart"):                     # MCU was configured by klippy: reset, then retry
        flasher._wait_for_reconnect()
        flasher.run_reactor_task(task)


if __name__ == "__main__":
    main()

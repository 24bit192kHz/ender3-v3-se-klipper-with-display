#!/usr/bin/env python3
"""Find the Ender 3 V3 SE on USB and tell what it runs.

usage: detect.py [PORT]      (Klipper's python, port is auto-detected)
Prints one line of key=value pairs, for example
  state=klipper port=/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 board=c13 mcu=stm32f103xe version=v1.0.1 bridge=255
state: klipper | marlin | silent (port found, no answer) | busy (port in use) | absent (no printer on USB)
board: c13 | c14 | c13? (stock firmware without board tag) | unknown. Exit code 0 for klipper/marlin, 1 otherwise.
The port must be free: stop the klipper service first.
"""
import glob, logging, os, signal, sys, time

KLIPPY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "klippy")
sys.path.insert(0, KLIPPY)
import serial                                     # pyserial from klippy-env

BOARDS = {"stm32f103": "c13", "stm32f401": "c14"}


def ports():
    found = sorted(glob.glob("/dev/serial/by-id/usb-1a86_USB_Serial*"))      # CH340 on the mainboard
    return found or sorted(glob.glob("/dev/ttyUSB*"))


def out(**kv):
    print(" ".join("%s=%s" % (k, str(v).replace(" ", "_")) for k, v in kv.items()))
    return 0 if kv.get("state") in ("klipper", "marlin") else 1


def probe_marlin(port):
    """Stock firmware: plain text at 115200, answers M115 with FIRMWARE_NAME."""
    try:
        s = serial.Serial(port, 115200, timeout=0.2, exclusive=True)
    except (OSError, serial.SerialException) as e:
        return "busy" if "busy" in str(e).lower() or "lock" in str(e).lower() else None, ""
    buf = b""
    try:
        time.sleep(0.5)
        s.reset_input_buffer()
        for _ in range(2):
            s.write(b"\nM115\n")
            end = time.time() + 1.5
            while time.time() < end:
                buf += s.read(512)
                if b"FIRMWARE_NAME" in buf and buf.rstrip().endswith(b"ok"):
                    break
            if b"FIRMWARE_NAME" in buf:
                return "marlin", buf.decode("latin-1", "replace")
    finally:
        s.close()
    return None, ""


def probe_klipper(port, baud=250000, timeout=12.0):
    """Klipper firmware: binary protocol; read its identify data (MCU type, version, constants)."""
    import reactor, serialhdl
    r = reactor.Reactor()
    sr = serialhdl.SerialReader(r)
    res = {}

    def connect(eventtime):
        try:
            sr.connect_uart(port, baud)
            mp = sr.get_msgparser()
            res["mcu"] = mp.get_constant("MCU", "")
            res["version"] = mp.get_version_info()[0]
            res["bridge"] = mp.get_constant("SERIAL_BRIDGE_RX_BUFF_SIZE", "")
        except Exception as e:
            res["error"] = str(e)
        r.end()

    def give_up(eventtime):
        r.end()
        return r.NEVER

    r.register_callback(connect)
    r.register_timer(give_up, r.monotonic() + timeout)
    r.run()
    try:
        sr.disconnect()
    except Exception:
        pass
    return res if res.get("mcu") else None


def main():
    logging.disable(logging.CRITICAL)            # serialhdl logs retries after we disconnect
    signal.signal(signal.SIGALRM, lambda *a: os._exit(out(state="silent", port=port, board="unknown") or 1))
    cand = sys.argv[1:] or ports()
    if not cand:
        return out(state="absent", board="unknown")
    global port
    port = cand[0]
    signal.alarm(40)                       # hard stop if a serial call hangs
    state, text = probe_marlin(port)
    if state == "busy":
        return out(state="busy", port=port, board="unknown")
    if state == "marlin":
        # Creality builds for the C14 (STM32F401) call themselves "Marlin V1.1.0_F401"; the C13 build
        # has no tag, so without "F401" the board is most likely, not certainly, a C13
        board = "c14" if "F401" in text.upper() else "c13?"
        ver = ""
        for part in text.replace("\r", "\n").split("\n"):
            if "FIRMWARE_NAME" in part:
                ver = part.split("FIRMWARE_NAME:")[1].split(" SOURCE_CODE_URL")[0].strip()
                break
        return out(state="marlin", port=port, board=board, version=ver or "?")
    k = probe_klipper(port)
    if k:
        mcu = k["mcu"]
        board = next((b for p, b in BOARDS.items() if mcu.startswith(p)), "unknown")
        return out(state="klipper", port=port, board=board, mcu=mcu, version=k["version"],
                   bridge=k["bridge"] or 192)
    return out(state="silent", port=port, board="unknown")


port = ""
if __name__ == "__main__":
    sys.exit(main())

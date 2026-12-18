"""PicoDeck stats sender - runs on your PC, sends CPU/GPU/RAM/network to the Pico OLED.

Install:  pip install pyserial psutil
Optional: pip install nvidia-ml-py   (NVIDIA GPU usage + temp)
          pip install pywin32        (any GPU on Windows via performance counters)
Run:      python picodeck_stats.py        (pythonw picodeck_stats.py = no window)

It finds the Pico's *console* serial port by itself, so it never blocks the
port PicoDeck Studio uses. Unplug/replug is handled automatically.
"""
import json
import os
import sys
import time

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "picodeck_stats.log")
_real_print = print
try:   # keep the log small when running silently all the time
    if os.path.getsize(LOG) > 512 * 1024:
        os.remove(LOG)
except OSError:
    pass


def print(*a):
    msg = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    try:
        _real_print(msg, flush=True)
    except Exception:
        pass   # pythonw has no console
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass

import psutil
import serial
from serial.tools import list_ports

VIDS = {0x239A, 0x2E8A}   # CircuitPython / Raspberry Pi USB vendor IDs
INTERVAL = 1.0            # seconds between updates


# ---------- GPU ----------
def make_gpu_reader():
    """Return (read_fn, source_name). read_fn() -> (usage %, temp C) or (None, None)."""
    try:
        import pynvml
        pynvml.nvmlInit()
        h = pynvml.nvmlDeviceGetHandleByIndex(0)

        def nv():
            u = pynvml.nvmlDeviceGetUtilizationRates(h).gpu
            t = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
            return u, t
        nv()
        return nv, "NVIDIA (NVML)"
    except Exception:
        pass

    if sys.platform == "win32":
        try:
            import win32pdh
            path = r"\GPU Engine(*engtype_3D)\Utilization Percentage"
            st = {"q": None, "cs": [], "at": 0}

            def build():
                if st["q"]:
                    win32pdh.CloseQuery(st["q"])
                q = win32pdh.OpenQuery()
                st["cs"] = [win32pdh.AddCounter(q, p) for p in win32pdh.ExpandCounterPath(path)]
                st["q"], st["at"] = q, time.time()
                win32pdh.CollectQueryData(q)

            def win():
                if time.time() - st["at"] > 15:   # new processes add new counter instances
                    build()
                    time.sleep(0.2)
                win32pdh.CollectQueryData(st["q"])
                tot = 0.0
                for c in st["cs"]:
                    try:
                        tot += win32pdh.GetFormattedCounterValue(c, win32pdh.PDH_FMT_DOUBLE)[1]
                    except Exception:
                        pass
                return min(100.0, tot), None
            build()
            return win, "Windows GPU counters"
        except Exception:
            pass

    return (lambda: (None, None)), "none (install nvidia-ml-py or pywin32)"


# ---------- serial ----------
def find_console():
    """Open the Pico port that is NOT the PicoDeck data port."""
    ports = list_ports.comports()
    print("Ports:", "; ".join("%s vid=%s pid=%s %s" % (p.device, hex(p.vid) if p.vid else None,
                                                     hex(p.pid) if p.pid else None, p.description)
                              for p in ports) or "none")
    for p in ports:
        if p.vid not in VIDS:
            continue
        try:
            s = serial.Serial(p.device, 115200, timeout=0.6, write_timeout=1)
        except serial.SerialException as e:
            print(p.device, "can't open:", e)   # busy, e.g. PicoDeck Studio has it open
            continue
        try:
            s.reset_input_buffer()
            s.write(b'{"cmd":"ping"}\n')
            ans = s.readline()
            if b"pico-macro" in ans:
                print(p.device, "is the data port (Studio), skipping")
                s.close()
                continue
            print(p.device, "chosen as console port, reply was", ans[:60])
            return s
        except Exception as e:
            print(p.device, "error:", e)
            s.close()
    return None


def main():
    print("PicoDeck stats helper starting, python", sys.version.split()[0])
    gpu, src = make_gpu_reader()
    print("GPU source:", src)
    psutil.cpu_percent(None)
    last_net, last_t = psutil.net_io_counters(), time.time()
    ser = None
    sent = 0

    while True:
        if ser is None:
            ser = find_console()
            if ser is None:
                print("Waiting for PicoDeck...")
                time.sleep(3)
                continue
            print("Sending stats on", ser.port)

        time.sleep(INTERVAL)
        now, net = time.time(), psutil.net_io_counters()
        dt = max(0.001, now - last_t)
        dn = (net.bytes_recv - last_net.bytes_recv) * 8 / dt / 1e6
        up = (net.bytes_sent - last_net.bytes_sent) * 8 / dt / 1e6
        last_net, last_t = net, now

        try:
            gu, gt = gpu()
        except Exception:
            gu, gt = None, None

        msg = {
            "t": "s",
            "cpu": round(psutil.cpu_percent(None)),
            "gpu": None if gu is None else round(gu),
            "gt": gt,
            "ram": round(psutil.virtual_memory().percent),
            "dn": round(dn, 1),
            "up": round(up, 1),
        }
        sent += 1
        if sent in (1, 5) or sent % 60 == 0:
            print("Sent #%d:" % sent, msg)
        try:
            ser.write((json.dumps(msg) + "\n").encode())
            if ser.in_waiting:
                ser.read(ser.in_waiting)     # drain anything the Pico prints
        except Exception as e:
            print("PicoDeck disconnected:", e)
            try:
                ser.close()
            except Exception:
                pass
            ser = None


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

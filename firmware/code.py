# code.py - Pico 9-key macro deck + PC stats OLED
# Keys: GP0..GP8 (3x3, each key between pin and GND)
# Mode button: GP15 -> toggles OLED between PC stats and key names
# OLED: SDA=GP16, SCL=GP17 (I2C0), SSD1306 128x64, addr 0x3C
#
# Two USB serial ports:
#   console port -> PC stats from picodeck_stats.py   {"t":"s","cpu":..,"gpu":..,"ram":..,"dn":..,"up":..}
#   data port    -> PicoDeck Studio config commands   {"cmd":"ping"|"get"|"set"|"test", ...}
#
# OLED screens (GP15 button switches the mode):
#   stats mode : CPU / GPU / RAM bars + download/upload Mbps
#                (falls back to key names if no stats for 4 s)
#   keys mode  : 3x3 key names
#   flash      : big key name / mode name for 1 s
#
# Action types:
#   {"type":"none"}
#   {"type":"keys","keys":["CONTROL","SHIFT","ESCAPE"]}
#   {"type":"text","text":"hello world"}
#   {"type":"media","code":"VOLUME_INCREMENT"}
#   {"type":"seq","steps":[{action..., "delay":100}, ...]}

import board, busio, digitalio, displayio, terminalio, vectorio, usb_hid, usb_cdc, json, time
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS
from adafruit_hid.keycode import Keycode
from adafruit_hid.consumer_control import ConsumerControl
from adafruit_hid.consumer_control_code import ConsumerControlCode
import adafruit_displayio_ssd1306
from adafruit_display_text import label

try:
    from i2cdisplaybus import I2CDisplayBus          # CircuitPython 9+
except ImportError:
    from displayio import I2CDisplay as I2CDisplayBus  # CircuitPython 8

NUM_KEYS = 9
KEY_PINS = [board.GP0, board.GP1, board.GP2,
            board.GP3, board.GP4, board.GP5,
            board.GP6, board.GP7, board.GP8]
MODE_PIN = board.GP15
CFG_PATH = "/macros.json"
STATS_TIMEOUT = 4.0   # s without stats -> show key grid
FLASH_TIME = 1.0      # s to show pressed key name

# ---------- config ----------
def default_cfg():
    return {"version": 1,
            "keys": [{"name": "K%d" % (i + 1), "action": {"type": "none"}}
                     for i in range(NUM_KEYS)]}

def load_cfg():
    try:
        with open(CFG_PATH) as f:
            c = json.load(f)
        if len(c.get("keys", [])) == NUM_KEYS:
            return c
    except (OSError, ValueError):
        pass
    return default_cfg()

def save_cfg(c):
    try:
        with open(CFG_PATH, "w") as f:
            json.dump(c, f)
        return True
    except OSError:      # read-only = dev mode
        return False

cfg = load_cfg()

# ---------- HID ----------
kb = Keyboard(usb_hid.devices)
layout = KeyboardLayoutUS(kb)
cc = ConsumerControl(usb_hid.devices)

def run(a):
    t = a.get("type", "none")
    if t == "keys":
        kb.send(*[getattr(Keycode, k) for k in a["keys"]])
    elif t == "text":
        layout.write(a["text"])
    elif t == "media":
        cc.send(getattr(ConsumerControlCode, a["code"]))
    elif t == "seq":
        for s in a["steps"]:
            run(s)
            time.sleep(s.get("delay", 50) / 1000)

# ---------- OLED ----------
displayio.release_displays()
try:
    i2c = busio.I2C(board.GP17, board.GP16)  # SCL, SDA
    disp = adafruit_displayio_ssd1306.SSD1306(
        I2CDisplayBus(i2c, device_address=0x3C), width=128, height=64)
except Exception as e:   # OLED missing / miswired -> keys still work
    print("OLED not found:", e)
    disp = None

white = displayio.Palette(1)
white[0] = 0xFFFFFF

# stats screen: 3 bar rows + network line
BX, BW, BH = 48, 80, 9
stats_g = displayio.Group()
bars = []
frame = displayio.Bitmap(BW, BH, 2)
for x in range(BW):
    frame[x, 0] = 1
    frame[x, BH - 1] = 1
for y in range(BH):
    frame[0, y] = 1
    frame[BW - 1, y] = 1
frame_pal = displayio.Palette(2)
frame_pal[1] = 0xFFFFFF
frame_pal.make_transparent(0)
for i, name in enumerate(("CPU", "GPU", "RAM")):
    y = i * 16
    lb = label.Label(terminalio.FONT, text=name + " --%", x=0, y=y + 6)
    bar = vectorio.Rectangle(pixel_shader=white, width=1, height=BH - 4,
                             x=BX + 2, y=y + 4)
    stats_g.append(lb)
    stats_g.append(displayio.TileGrid(frame, pixel_shader=frame_pal, x=BX, y=y + 2))
    stats_g.append(bar)
    bars.append((name, lb, bar))
net_lbl = label.Label(terminalio.FONT, text="D  --  U  -- Mbps", x=0, y=56)
stats_g.append(net_lbl)

# key grid screen
keys_lbl = label.Label(terminalio.FONT, text="", x=0, y=5, line_spacing=1.0)
keys_g = displayio.Group()
keys_g.append(keys_lbl)

# big flash screen
flash_lbl = label.Label(terminalio.FONT, text="", scale=3,
                        anchor_point=(0.5, 0.5), anchored_position=(64, 32))
flash_g = displayio.Group()
flash_g.append(flash_lbl)

def render_keys(status):
    names = [k.get("name", "")[:6] for k in cfg["keys"]]
    rows = ["{:<7}{:<7}{:<7}".format(*names[r * 3:r * 3 + 3]) for r in range(3)]
    keys_lbl.text = status[:21] + "\n" + "\n".join(rows)

def flash(text):
    global flash_until
    flash_lbl.text = text[:6]
    flash_until = time.monotonic() + FLASH_TIME

def apply_stats(m):
    for (name, lb, bar), k in zip(bars, ("cpu", "gpu", "ram")):
        v = m.get(k)
        if v is None:
            lb.text = name + " --%"
            bar.width = 1
        else:
            v = max(0, min(100, int(v)))
            lb.text = "%s%3d%%" % (name, v)
            bar.width = max(1, v * (BW - 4) // 100)
    dn, up = m.get("dn"), m.get("up")
    if dn is None or up is None:
        net_lbl.text = "D  --  U  -- Mbps"
    else:
        net_lbl.text = "D%5.1f U%5.1f Mbps" % (min(dn, 999.9), min(up, 999.9))

def show(g):
    if disp and disp.root_group is not g:
        disp.root_group = g

render_keys("Waiting for stats")
flash_until = 0
last_stats = -100
mode = "stats"          # "stats" or "keys", toggled by GP15

# ---------- buttons ----------
keys = []
for p in KEY_PINS:
    d = digitalio.DigitalInOut(p)
    d.switch_to_input(pull=digitalio.Pull.UP)
    keys.append(d)
last = [True] * NUM_KEYS
mode_btn = digitalio.DigitalInOut(MODE_PIN)
mode_btn.switch_to_input(pull=digitalio.Pull.UP)
mode_last = True

# ---------- serial ----------
data = usb_cdc.data
con = usb_cdc.console
dbuf = b""
cbuf = b""

def reply(obj):
    if data:
        data.write((json.dumps(obj) + "\n").encode())

def handle_cmd(line):
    global cfg
    try:
        m = json.loads(line)
    except ValueError:
        return reply({"ok": False, "err": "bad json"})
    cmd = m.get("cmd")
    if cmd == "ping":
        reply({"ok": True, "dev": "pico-macro", "fw": 2, "keys": NUM_KEYS})
    elif cmd == "get":
        reply({"ok": True, "config": cfg})
    elif cmd == "set":
        new = m.get("config")
        if not new or len(new.get("keys", [])) != NUM_KEYS:
            return reply({"ok": False, "err": "need %d keys" % NUM_KEYS})
        cfg = new
        render_keys("Saved")
        if save_cfg(new):
            flash("Saved")
            reply({"ok": True})
        else:
            flash("NoSave")
            reply({"ok": False, "err": "read-only: dev mode, applied until reboot"})
    elif cmd == "test":
        try:
            run(cfg["keys"][int(m["key"])]["action"])
            reply({"ok": True})
        except Exception as e:
            reply({"ok": False, "err": str(e)})
    else:
        reply({"ok": False, "err": "unknown cmd"})

def handle_stats(line):
    global last_stats
    try:
        m = json.loads(line)
    except ValueError:
        return
    if m.get("t") == "s":
        apply_stats(m)
        last_stats = time.monotonic()

def pump(port, buf, handler):
    if port and port.in_waiting:
        buf += port.read(port.in_waiting)
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            line = line.strip()
            if line:
                try:
                    handler(line.decode())
                except UnicodeError:
                    pass
        if len(buf) > 8192:
            buf = b""
    return buf

# ---------- main loop ----------
while True:
    for i, k in enumerate(keys):
        v = k.value
        if not v and last[i]:
            entry = cfg["keys"][i]
            flash(entry.get("name", "K%d" % (i + 1)))
            try:
                run(entry["action"])
            except Exception:
                flash("ERR %d" % (i + 1))
        last[i] = v

    mv = mode_btn.value
    if not mv and mode_last:
        mode = "keys" if mode == "stats" else "stats"
        flash("Keys" if mode == "keys" else "Stats")
        render_keys("Macro Deck" if mode == "keys" else "Waiting for stats")
    mode_last = mv

    dbuf = pump(data, dbuf, handle_cmd)
    cbuf = pump(con, cbuf, handle_stats)

    now = time.monotonic()
    if now < flash_until:
        show(flash_g)
    elif mode == "stats" and now - last_stats < STATS_TIMEOUT:
        show(stats_g)
    else:
        show(keys_g)

    time.sleep(0.01)

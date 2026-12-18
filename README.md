# PicoDeck

<p align="center">
  <img src="images/oled-stats.jpg" alt="PicoDeck showing live CPU, GPU, RAM and network stats on the OLED" width="420">
</p>

A 9-key USB macro deck built on a Raspberry Pi Pico, with an SSD1306 OLED that shows live PC stats (CPU, GPU, RAM, network) and a browser-based configurator.

- **9 programmable keys**: shortcuts, typed text, media keys, or multi-step sequences
- **Macros saved on the Pico**: works on any PC once configured, no software needed for the keys
- **OLED**: live CPU / GPU / RAM bars and download/upload speed, or the 3×3 key names
- **Mode button**: switches the OLED between stats and key names
- **PicoDeck Studio**: web configurator over Web Serial (Chrome / Edge), no install

## In action

| Live PC stats | Key names screen |
|---|---|
| <img src="images/oled-stats.jpg" alt="OLED showing CPU, GPU and RAM bars and network speed" width="380"> | <img src="images/oled-keys.jpg" alt="OLED showing the 3x3 key labels" width="380"> |

| Key press: Play | Key press: Next |
|---|---|
| <img src="images/press-play.jpg" alt="OLED flashing Play after a key press" width="380"> | <img src="images/press-next.jpg" alt="OLED flashing Next after a key press" width="380"> |

| Mode button → Keys | Mode button → Stats |
|---|---|
| <img src="images/mode-keys.jpg" alt="OLED flashing Keys after pressing the mode button" width="380"> | <img src="images/mode-stats.jpg" alt="OLED flashing Stats after pressing the mode button" width="380"> |

## Build photos

Hand-wired on a 7×9 cm double-sided perfboard. The Pico sits in female headers so it can be removed, and the OLED is on a small stripboard riser above it. The back is wired point-to-point with solder bridges for the shared GND rails, and the wiring is covered with hot glue for strain relief and insulation.

| Top view | Angled view |
|---|---|
| <img src="images/top.jpg" alt="Top view of the Pico, 9 buttons and OLED" width="380"> | <img src="images/angled.jpg" alt="Angled view of the macro deck" width="380"> |

| Side view | |
|---|---|
| <img src="images/side.jpg" alt="Side view showing the Pico in headers and the OLED riser" width="380"> | |

| Back wiring (before glue) | Back (finished, hot-glued) |
|---|---|
| <img src="images/wiring-back.jpg" alt="Point-to-point wiring on the back of the perfboard" width="380"> | <img src="images/back-hot-glue.jpg" alt="Back of the board covered in hot glue" width="380"> |

## Hardware

| Part | Qty |
|---|---|
| Raspberry Pi Pico (RP2040) | 1 |
| Push buttons (tactile or MX switches) | 10 |
| SSD1306 0.96" I2C OLED, 128×64 | 1 |
| Wires / PCB | — |

## Wiring

Each button goes between its GPIO pin and GND. No resistors needed: internal pull-ups are used.

| Function | GPIO | Physical pin |
|---|---|---|
| K1, K2, K3 | GP0, GP1, GP2 | 1, 2, 4 |
| K4, K5, K6 | GP3, GP4, GP5 | 5, 6, 7 |
| K7, K8, K9 | GP6, GP7, GP8 | 9, 10, 11 |
| Mode button (OLED stats / keys) | GP15 | 20 |
| OLED SDA | GP16 | 21 |
| OLED SCL | GP17 | 22 |
| OLED VCC | 3V3(OUT) | 36 |
| GND (buttons + OLED) | GND | 38 (or any GND) |

```
[K1] [K2] [K3]
[K4] [K5] [K6]
[K7] [K8] [K9]      [MODE]
```

## Firmware setup (CircuitPython)

1. Hold **BOOTSEL**, plug in the Pico, and drag the CircuitPython `.uf2` for the Raspberry Pi Pico from [circuitpython.org](https://circuitpython.org/board/raspberry_pi_pico/) onto the `RPI-RP2` drive. Tested on CircuitPython 11.0.0.
2. From the [Adafruit CircuitPython Bundle](https://github.com/adafruit/Adafruit_CircuitPython_Bundle/releases) matching your CircuitPython version, copy these into `CIRCUITPY/lib/`:
   - `adafruit_hid/`
   - `adafruit_display_text/`
   - `adafruit_displayio_ssd1306.mpy`
3. Copy `firmware/boot.py`, `firmware/code.py` and `firmware/macros.json` to the root of `CIRCUITPY`.
4. Replug the Pico.

### Normal mode and dev mode

`boot.py` makes the Pico's flash writable by the Pico so it can save macros. In this **normal mode** the `CIRCUITPY` drive is read-only to your PC.

To edit files on the Pico, **hold K1 (GP0) while plugging it in**. This is **dev mode**: the drive is writable from the PC, but the Pico can't save macros.

## PC stats helper

The Pico can't read your PC's stats, so `pc/picodeck_stats.py` sends them over USB once a second.

```
pip install -r pc/requirements.txt
python pc/picodeck_stats.py
```

On Windows you can double-click `pc/Start PicoDeck Stats.bat`, which installs the packages and starts the helper in a window.

**Run silently at login (Windows):**

1. Put the project in `Documents\PicoDeck` (the launcher expects the helper at `%USERPROFILE%\Documents\PicoDeck\picodeck_stats.py`), or edit the path in the `.vbs`.
2. Press `Win+R`, type `shell:startup`, and copy `pc/PicoDeck Stats (silent).vbs` into that folder.

To stop it, end `pythonw.exe` in Task Manager. The helper writes `picodeck_stats.log` next to itself, capped at 512 KB.

GPU usage comes from NVML on NVIDIA cards, otherwise from Windows GPU performance counters. Network figures are live throughput in Mbps, not a speed test.

## PicoDeck Studio

Open `studio/index.html` in **Chrome or Edge**, click **Connect device**, pick a key, assign an action, then **Save to device**.

- Function library with common shortcuts (edit, system, media, browser, developer)
- Shortcut recorder, modifier buttons, text, media and sequence editors
- Read the macros already on the Pico, test a key, undo, import/export profiles as JSON

The Pico shows up as two serial ports. Studio tries them all and uses the one the firmware answers on.

## How it works

The Pico exposes two USB serial ports:

| Port | Used by | Messages (newline-delimited JSON) |
|---|---|---|
| Console | Stats helper | `{"t":"s","cpu":12,"gpu":2,"ram":70,"dn":3.1,"up":0.2}` |
| Data | PicoDeck Studio | `{"cmd":"ping"}`, `{"cmd":"get"}`, `{"cmd":"set","config":{...}}`, `{"cmd":"test","key":0}` |

### Macro format (`macros.json`)

```json
{"version": 1, "keys": [
  {"name": "Copy", "action": {"type": "keys", "keys": ["CONTROL", "C"]}},
  {"name": "Vol+", "action": {"type": "media", "code": "VOLUME_INCREMENT"}},
  {"name": "Hi",   "action": {"type": "text", "text": "hello\n"}},
  {"name": "CMD",  "action": {"type": "seq", "steps": [
      {"type": "keys", "keys": ["GUI", "R"], "delay": 400},
      {"type": "text", "text": "cmd\n", "delay": 50}]}}
]}
```

Key names are [`adafruit_hid` Keycode](https://docs.circuitpython.org/projects/hid/en/latest/api.html#adafruit-hid-keycode-keycode) names; media codes are `ConsumerControlCode` names. Text uses the US keyboard layout. Labels show on the OLED, up to 6 characters. A config always has exactly 9 keys.

## Repository layout

```
firmware/   boot.py, code.py, macros.json  (copy to CIRCUITPY)
pc/         picodeck_stats.py, launchers, requirements.txt
studio/     index.html  (PicoDeck Studio)
```

## License

MIT, see [LICENSE](LICENSE).

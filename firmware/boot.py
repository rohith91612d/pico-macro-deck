# boot.py - runs once at power-up, before code.py
# Normal mode : Pico can save macros (PC sees CIRCUITPY drive as read-only)
# Dev mode    : hold K1 (GP0) while plugging in -> PC can edit code.py, Pico can't save
import board, digitalio, storage, usb_cdc

btn = digitalio.DigitalInOut(board.GP0)
btn.switch_to_input(pull=digitalio.Pull.UP)
dev_mode = not btn.value
btn.deinit()

# console = REPL/debug port, data = port the desktop app talks to
usb_cdc.enable(console=True, data=True)

if not dev_mode:
    storage.remount("/", readonly=False)

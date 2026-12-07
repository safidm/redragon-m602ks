# Redragon M602KS Linux Control CLI

Use the CLI to check the wireless battery level, select lighting modes and remap buttons. Hardware access targets the Redragon M602KS receiver with USB ID `258a:002f`. A cable connection that enumerates with a different product ID needs separate protocol verification.

## Installation

Use Linux and Python 3.10 or newer. Lighting and buttons use Linux hidraw through the Python standard library. Battery monitoring also needs HIDAPI and its Python wrapper.

1. Install the native HIDAPI library. On Fedora, run `sudo dnf install hidapi`. On Debian or Ubuntu, run `sudo apt install libhidapi-hidraw0`.
2. From the repository directory, install the Python dependency in a virtual environment.

   ```sh
   python3 -m venv .venv
   . .venv/bin/activate
   python3 -m pip install -r requirements.txt
   ```

3. On systems using systemd-logind, the following rule grants the active local user access to interface 1 of this receiver. This replaces the old vendor-wide rule at the same path. The two matches check the USB device and interface separately because they are different sysfs ancestors.

   ```sh
   sudo tee /etc/udev/rules.d/50-redragon.rules >/dev/null <<'RULES'
   SUBSYSTEM=="hidraw", ATTRS{idVendor}=="258a", ATTRS{idProduct}=="002f", ENV{.REDRAGON_RECEIVER}="1"
   SUBSYSTEM=="hidraw", ENV{.REDRAGON_RECEIVER}=="1", ATTRS{bInterfaceNumber}=="01", TAG+="uaccess"
   RULES
   sudo udevadm control --reload-rules
   ```

   Unplug and reconnect the receiver. Run the CLI as your normal user.

## Battery

```sh
python3 cli.py battery
```

The wireless receiver reports a percentage. Readings may fluctuate slightly between queries.

## Lighting

```sh
python3 cli.py lighting                       # List modes
python3 cli.py lighting steady                # Show mode options
python3 cli.py lighting breathing set         # Select breathing
python3 cli.py lighting steady colour red     # Select steady and set red
python3 cli.py lighting steady colour 0 0 255 # Set blue using RGB values
python3 cli.py lighting off set               # Turn lighting off
```

The mode numbers are 0 off, 1 colourful streaming, 2 steady, 3 breathing, 4 colourful tail, 5 neon, 6 colourful steady, 7 flicker, 8 star twinkle and 9 wave.

Some mode-specific settings still have unverified report offsets. The layout is defined near the top of `hid_functions/lighting.py`. Writes touching overlapping fields are rejected before a configuration report is sent, including a combined command containing one of those fields. This affects streaming speed, steady brightness, breathing colour slot 7, trail speed, neon speed, colourful-steady slot 1 and both flicker colours. Selecting these modes with `set` remains available. A complete 520-byte configuration read is required for lighting writes.

## Buttons

```sh
python3 cli.py buttons
python3 cli.py buttons set dpi_minus play_pause
```

The first command reads the receiver's button assignments. Unknown actions are displayed as hex bytes. A remap starts with the receiver's current report, updates the selected button, and reads the assignment back before reporting success. An old `~/.config/redragon-control/button_config.json` is ignored. Keep the mouse awake when reading or changing settings.

## Limitations and tests

DPI sensitivity adjustment and custom macro programming are unavailable. The existing button actions include DPI up, DPI down and DPI cycle.

Run the regression tests without a mouse or HIDAPI installed:

```sh
python3 -m unittest discover -s tests -v
```

## License

This project is provided as-is for personal use. It is not affiliated with or endorsed by Redragon.

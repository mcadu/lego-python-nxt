# lego-python-nxt

`NxtBrick` wraps the `nxt-python` connection and exposes the brick's LCD and
buttons as `brick.lcd` and `brick.buttons`. `LcdDisplay` writes to the LEGO NXT's
100x64 monochrome LCD through the firmware's `Display.mod` I/O map.

## Getting started

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git,
then clone the repository and install its dependencies:

```powershell
git clone https://github.com/mcadu/lego-python-nxt.git
Set-Location lego-python-nxt
uv sync
```

The project requires Python 3.15 or newer. `uv sync` creates the local `.venv`
and can download the required Python version if it is not installed.

## Use the brick API

```python
from nxt_python import Button, NxtBrick

def on_button_press(button: Button) -> None:
    print(f"{button.name.title()} pressed.")


with NxtBrick.find(name="NXT") as brick:
    monitor = brick.buttons.start_monitoring(
        on_button_press,
        stop_on=Button.ESCAPE,
    )
    brick.lcd.write_text("Hello, NXT!")
    # Other brick work can run here while the monitor polls in the background.
    monitor.join()
```

`NxtBrick.find()` returns a context manager that closes the connection when the
`with` block ends. Button callbacks run on a background thread. Use
`monitor.stop()` to stop polling early; an optional `stop_on` button stops the
monitor after that button is pressed. Polling or callback errors are raised by
`monitor.join()` and when the brick context closes.

## Run the LCD example

Turn on the brick, connect it via USB, and run:

```powershell
uv run python main.py
```

The example searches for a brick named `NXT`. Change the name in `main.py` if
your brick has a different name. On Windows, USB communication also requires a
working libusb installation; see the upstream
[installation guide](https://ni.srht.site/nxt-python/latest/installation.html#usb).
The example has not yet been verified on physical hardware, and the brick's
firmware may redraw the screen. After writing the LCD message, it polls the
brick's buttons, prints each newly pressed button, and exits when Escape is
pressed.

Coordinates start at the top-left. Each `brick.lcd.write_text` call clears and
redraws the display; `brick.lcd.clear()` clears it. The LCD framebuffer is
written to the `Display.mod` I/O map at offset 119.
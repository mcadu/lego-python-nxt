# lego-python-nxt

`LcdDisplay` writes text to the LEGO NXT's 100x64 monochrome LCD through the
`nxt` Brick API. It locates the firmware's `Display.mod` module and writes the
framebuffer through `Brick.write_io_map`, splitting it into small writes.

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
firmware may redraw the screen.

Coordinates start at the top-left. Each `write_text` call clears and redraws the
display; `lcd.clear(brick)` clears it. The LCD framebuffer is written to the
`Display.mod` I/O map at offset 119.
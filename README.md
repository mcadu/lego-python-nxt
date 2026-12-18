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

## How button monitoring uses a thread

`brick.buttons.start_monitoring()` creates and starts one background thread. It
returns a `ButtonMonitor` immediately, so the calling thread can continue with
other work. Only one monitor can run for a given `brick.buttons` object.

The monitor checks Escape, Right, Left, and Enter in turn by querying the
connected NXT's `Button.mod` I/O map. It remembers which buttons were pressed
in the previous check and calls `on_press(button)` only when a button changes
from released to pressed. Holding a button does not produce repeated callbacks;
releasing it allows a later press to be reported. By default, it waits 0.1
seconds between polling rounds.

The callback runs on the monitor thread, not the thread that called
`start_monitoring()`. Keep it brief so it does not delay the next poll. When
`stop_on` matches a newly pressed button, the callback runs first and then the
monitor exits. Otherwise, call `monitor.stop()` to signal it to stop and wait
for its thread to finish. `monitor.join()` waits without requesting a stop;
with a timeout, it returns if the thread is still running. Polling and callback
exceptions are saved by the monitor and re-raised by `join()` after its thread
has finished. Exiting the `NxtBrick` context stops the monitor before closing
the connection.

```mermaid
sequenceDiagram
    participant App as Calling thread
    participant Buttons as brick.buttons
    participant Worker as Monitor thread
    participant Callback as on_press callback
    participant NXT as NXT brick

    App->>Buttons: start_monitoring(on_press, poll_interval, stop_on)
    Buttons->>Worker: create and start
    Buttons-->>App: return ButtonMonitor
    Note over App,Worker: The calling thread can continue other work
    Note over App,Worker: join waits without stopping
    Note over App,Worker: stop signals and waits
    loop Until stopped or stop_on is pressed
        Worker->>Buttons: is_pressed(button)
        Buttons->>NXT: Request button state
        NXT-->>Buttons: Pressed / released
        Buttons-->>Worker: Button state
        opt Newly pressed button
            Worker->>Callback: Call on_press(button)
        end
        opt Newly pressed button matches stop_on
            Worker->>Worker: Exit polling loop
        end
        Worker->>Worker: Wait poll_interval (interruptible by stop)
    end
    Worker-->>App: Thread finishes and join returns or raises saved error
```

## Run the LCD example

On Windows, make the libusb DLL installed by `uv sync` visible to PyUSB in the
current PowerShell session:

```powershell
$env:PATH = (Resolve-Path .venv\Lib\site-packages\libusb_package).Path + ";" + $env:PATH
```

Repeat this step in each new PowerShell session. Without it, PyUSB may report
`No backend available` even though `libusb-package` is installed.

Turn on the brick, connect it via USB, and run:

```powershell
uv run python main.py
```

The example searches for a brick named `NXT`. Change the name in `main.py` if
your brick has a different name. On Windows, USB communication also requires a
compatible USB device driver; see the upstream
[installation guide](https://ni.srht.site/nxt-python/latest/installation.html#usb).
The physical LCD output has not been verified, and the brick's firmware may
redraw the screen. After writing the LCD message, the example opens a small
Tk window (`nxt_python.viewer.BrickViewer`) that shows the framebuffer read back
from the brick, scaled 5x, and the live state of the Escape, Right, Left, and
Enter buttons. The read-back checks firmware memory, not the physical LCD. The
window closes when you close it or press Escape on the brick. The viewer uses
one background thread for all brick I/O, so it does not run alongside
`start_monitoring()` on the same brick.

Coordinates start at the top-left. Each `brick.lcd.write_text` call clears and
redraws the display; `brick.lcd.clear()` clears it. The LCD framebuffer is
written to the `Display.mod` I/O map at offset 119.
Use `brick.lcd.read_framebuffer()` to read the current 800-byte framebuffer;
each byte holds eight vertical pixels, with the top pixel in the least
significant bit.
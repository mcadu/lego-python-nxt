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

## Use sensors with the brick viewer

Create a sensor for each connected port and call `run()` to start its own
background poller. The existing viewer displays all sensors registered with
the brick, including sensors added after the viewer starts.

```python
from nxt_python import NxtBrick, Port, TouchSensor, UltrasonicSensor
from nxt_python.viewer import BrickViewer

with NxtBrick.find(name="NXT") as brick:
    touch = TouchSensor(brick, Port.S1)
    distance = UltrasonicSensor(brick, Port.S2)
    touch.run()
    distance.run()
    BrickViewer(brick).run()
```

Also available are `LightSensor`, `SoundSensor`, `ColorSensor`, and
`TemperatureSensor` (LEGO NXT digital temperature sensor, part 62840).
The brick has four input ports (`Port.S1` through `Port.S4`); each port can
have only one registered sensor. Light and sound readings are raw values
from 0 to 1023, distance is in centimeters, temperature is in Celsius, and
color is a `nxt.sensor.generic.Color.DetectedColor` enum. Touch readings are
booleans.

`sensor.value` returns the latest reading, or `None` before the first reading.
Use `sensor.stop()` to stop a poller and `sensor.run()` to restart it. The
optional `poll_interval` constructor argument is in seconds (default 0.1).
The brick context stops all sensor pollers before disconnecting. A polling
error is raised once by the viewer, `sensor.value`, `sensor.join()`, or
`sensor.stop()`, whichever observes it first.

## Use motors

Create a motor for each output port and control it through the upstream
`nxt-python` motor implementation:

```python
from nxt_python import Motor, MotorPort, NxtBrick

with NxtBrick.find(name="NXT") as brick:
    left = Motor(brick, MotorPort.A)
    left.run(power=75)
    left.turn(power=75, tacho_units=360)
    left.brake()
```

The brick has three output ports (`MotorPort.A`, `MotorPort.B`, and
`MotorPort.C`). Each port can have only one registered motor. `run()`, `brake()`,
`idle()`/`stop()`, `weak_turn()`, `turn()`, `reset_position()`, and `get_tacho()`
are available. The brick context stops all registered motors before disconnecting.

### Touch sensor example

Connect the touch sensor to port 1. In [main.py](main.py), add the import:

```python
from nxt_python import Port, TouchSensor
```

Inside `with brick:`, before `BrickViewer(brick).run()`, add:

```python
touch = TouchSensor(brick, Port.S1)
touch.run()
```

The viewer shows **Pressed** or **Released**. In code, `touch.value` is `True`
when pressed, `False` when released, or `None` before the first reading. The
sensor stops automatically when the brick closes.

### Toggle a motor with the touch sensor

This example connects a touch sensor to input port 1 and a motor to output
port A. Pressing the sensor starts the motor; pressing it again stops the
motor. While the motor is driving, its tachometer position is printed.

```python
import time

from nxt_python import Motor, MotorPort, NxtBrick, Port, TouchSensor

with NxtBrick.find(name="NXT") as brick:
    touch = TouchSensor(brick, Port.S1)
    motor = Motor(brick, MotorPort.A)

    touch.run()
    driving = False
    previously_pressed = False

    try:
        while True:
            is_pressed = touch.value is True

            if is_pressed and not previously_pressed:
                driving = not driving
                if driving:
                    motor.run(power=75)
                    print("Motor started")
                else:
                    motor.stop()
                    print("Motor stopped")

            if driving:
                tacho = motor.get_tacho()
                print(f"Motor position: {tacho.tacho_count}")

            previously_pressed = is_pressed
            time.sleep(0.1)
    finally:
        motor.stop()
```

`motor.stop()` makes the motor idle. The `previously_pressed` check detects
a new press instead of reacting continuously while the touch sensor remains
held. The brick context also stops the motor and touch sensor when the block
ends.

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
one background thread for LCD and button I/O, and each running sensor uses a
separate poller. Do not run `start_monitoring()` alongside the viewer on the
same brick.

Coordinates start at the top-left. Each `brick.lcd.write_text` call clears and
redraws the display; `brick.lcd.clear()` clears it. The LCD framebuffer is
written to the `Display.mod` I/O map at offset 119.
Use `brick.lcd.read_framebuffer()` to read the current 800-byte framebuffer;
each byte holds eight vertical pixels, with the top pixel in the least
significant bit.
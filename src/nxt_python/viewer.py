import tkinter as tk
from dataclasses import dataclass
from enum import Enum
from queue import Empty, Queue
from threading import Event, Thread

from .brick import NxtBrick
from .buttons import Button
from .lcd import LCD_HEIGHT, LCD_WIDTH
from .sensors import Port, Sensor

PIXEL_SCALE = 5
REFRESH_INTERVAL_MS = 50
POLL_INTERVAL_SECONDS = 0.1
DARK_PIXEL = 0
LIGHT_PIXEL = 255
PRESSED_COLOR = "#2e8b57"
RELEASED_COLOR = "#d9d9d9"


@dataclass(frozen=True)
class BrickSnapshot:
    framebuffer: bytes
    pressed: frozenset[Button]
    sensors: tuple["SensorSnapshot", ...] = ()


@dataclass(frozen=True)
class SensorSnapshot:
    port: Port
    label: str
    reading: str


def read_sensor(sensor: Sensor[object]) -> SensorSnapshot:
    value = sensor.value
    if value is None:
        reading = "Waiting" if sensor.is_running else "Stopped"
    elif isinstance(value, bool):
        reading = "Pressed" if value else "Released"
    elif isinstance(value, Enum):
        reading = value.name.title()
    else:
        reading = f"{value}{sensor.unit}"
    if value is not None and not sensor.is_running:
        reading += " (stopped)"
    return SensorSnapshot(
        sensor.port, f"{sensor.port.name} {type(sensor).__name__}", reading
    )


def framebuffer_to_pgm(framebuffer: bytes) -> bytes:
    """Convert the NXT's vertical-page framebuffer to a binary PGM image."""
    pixels = bytearray(LCD_WIDTH * LCD_HEIGHT)
    for y in range(LCD_HEIGHT):
        page_offset = (y // 8) * LCD_WIDTH
        bit = 1 << (y % 8)
        for x in range(LCD_WIDTH):
            pixels[y * LCD_WIDTH + x] = (
                DARK_PIXEL if framebuffer[page_offset + x] & bit else LIGHT_PIXEL
            )
    return b"P5 %d %d 255\n" % (LCD_WIDTH, LCD_HEIGHT) + bytes(pixels)


def read_snapshot(brick: NxtBrick) -> BrickSnapshot:
    return BrickSnapshot(
        framebuffer=brick.lcd.read_framebuffer(),
        pressed=frozenset(
            button for button in Button if brick.buttons.is_pressed(button)
        ),
        sensors=tuple(read_sensor(sensor) for sensor in brick.sensors),
    )


class BrickViewer:
    """Shows the brick's LCD framebuffer and live button states in a window.

    All brick I/O happens on one worker thread; the Tk thread only renders.
    The window closes when Escape is pressed on the brick.
    """

    def __init__(self, brick: NxtBrick) -> None:
        self._brick = brick
        self._snapshots: Queue[BrickSnapshot] = Queue(maxsize=1)
        self._stop_event = Event()
        self._error: Exception | None = None

        self._root = tk.Tk()
        self._root.title("NXT")
        self._root.resizable(False, False)
        self._root.protocol("WM_DELETE_WINDOW", self._close)

        self._image = tk.PhotoImage(
            data=framebuffer_to_pgm(bytes(LCD_WIDTH * LCD_HEIGHT // 8)),
            format="PPM",
        )
        self._lcd_image = self._image.zoom(PIXEL_SCALE)
        self._lcd = tk.Label(self._root, image=self._lcd_image, borderwidth=2, relief="sunken")
        self._lcd.pack(padx=10, pady=10)

        button_row = tk.Frame(self._root)
        button_row.pack(padx=10, pady=(0, 10))
        self._button_labels = {
            button: tk.Label(
                button_row,
                text=button.name.title(),
                width=8,
                relief="raised",
                bg=RELEASED_COLOR,
            )
            for button in Button
        }
        for label in self._button_labels.values():
            label.pack(side="left", padx=3)

        self._sensor_frame = tk.Frame(self._root)
        self._sensor_labels: dict[Port, tk.Label] = {}

    def run(self) -> None:
        worker = Thread(target=self._poll, name="NXT viewer poller", daemon=True)
        worker.start()
        self._root.after(REFRESH_INTERVAL_MS, self._refresh)
        try:
            self._root.mainloop()
        finally:
            self._stop_event.set()
            worker.join()
        if self._error is not None:
            raise self._error

    def _close(self) -> None:
        self._stop_event.set()
        self._root.destroy()

    def _poll(self) -> None:
        try:
            while not self._stop_event.is_set():
                snapshot = read_snapshot(self._brick)
                try:
                    self._snapshots.get_nowait()
                except Empty:
                    pass
                self._snapshots.put(snapshot)
                self._stop_event.wait(POLL_INTERVAL_SECONDS)
        except Exception as error:
            self._error = error

    def _refresh(self) -> None:
        try:
            snapshot = self._snapshots.get_nowait()
        except Empty:
            snapshot = None

        if snapshot is not None:
            self._image = tk.PhotoImage(
                data=framebuffer_to_pgm(snapshot.framebuffer), format="PPM"
            )
            self._lcd_image = self._image.zoom(PIXEL_SCALE)
            self._lcd.configure(image=self._lcd_image)
            for button, label in self._button_labels.items():
                pressed = button in snapshot.pressed
                label.configure(
                    bg=PRESSED_COLOR if pressed else RELEASED_COLOR,
                    relief="sunken" if pressed else "raised",
                )
            for sensor in snapshot.sensors:
                if sensor.port not in self._sensor_labels:
                    if not self._sensor_labels:
                        self._sensor_frame.pack(fill="x", padx=10, pady=(0, 10))
                    label = tk.Label(self._sensor_frame, anchor="w")
                    label.pack(fill="x")
                    self._sensor_labels[sensor.port] = label
                self._sensor_labels[sensor.port].configure(
                    text=f"{sensor.label}: {sensor.reading}"
                )
            if Button.ESCAPE in snapshot.pressed:
                self._close()
                return

        if self._error is not None:
            self._close()
            return
        self._root.after(REFRESH_INTERVAL_MS, self._refresh)

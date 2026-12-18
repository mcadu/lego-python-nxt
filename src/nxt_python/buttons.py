from collections.abc import Callable
from enum import IntEnum
from threading import Event, Lock, Thread, current_thread

from nxt.brick import Brick


BUTTON_MODULE_FILENAME = "Button.mod"
BUTTON_STATE_OFFSET = 32
BUTTON_PRESSED_MASK = 0x80


class Button(IntEnum):
    ESCAPE = 0
    RIGHT = 1
    LEFT = 2
    ENTER = 3


class NxtButtons:
    def __init__(self, brick: Brick, module_search_lock: Lock | None = None) -> None:
        self._brick = brick
        self._monitor: ButtonMonitor | None = None
        self._module_id: int | None = None
        self._module_search_lock = module_search_lock or Lock()

    def is_pressed(self, button: Button) -> bool:
        if self._module_id is None:
            with self._module_search_lock:
                modules = [
                    (module_id, io_map_size)
                    for name, module_id, _, io_map_size in self._brick.find_modules(
                        BUTTON_MODULE_FILENAME
                    )
                    if name.casefold() == BUTTON_MODULE_FILENAME.casefold()
                ]
            if not modules:
                raise LookupError(f"NXT module {BUTTON_MODULE_FILENAME!r} was not found")
            if len(modules) > 1:
                raise RuntimeError(f"multiple {BUTTON_MODULE_FILENAME!r} modules found")
            module_id, io_map_size = modules[0]
            if BUTTON_STATE_OFFSET + len(Button) > io_map_size:
                raise RuntimeError("Button I/O map is too small for the button states")
            self._module_id = module_id

        module_id, data = self._brick.read_io_map(
            self._module_id, BUTTON_STATE_OFFSET + button.value, 1
        )
        if module_id != self._module_id or len(data) != 1:
            raise OSError("NXT did not return the requested button state")
        return bool(data[0] & BUTTON_PRESSED_MASK)

    def start_monitoring(
        self,
        on_press: Callable[[Button], None],
        poll_interval: float = 0.1,
        stop_on: Button | None = None,
    ) -> ButtonMonitor:
        if self._monitor is not None:
            if self._monitor.is_running:
                raise RuntimeError("button monitoring is already running")
            self._monitor.join()
            self._monitor = None

        monitor = ButtonMonitor(self, on_press, poll_interval, stop_on)
        self._monitor = monitor
        try:
            monitor.start()
        except RuntimeError:
            self._monitor = None
            raise
        return monitor

    def stop_monitoring(self) -> None:
        monitor = self._monitor
        if monitor is None:
            return

        try:
            monitor.stop()
        finally:
            if not monitor.is_running:
                self._monitor = None


class ButtonMonitor:
    def __init__(
        self,
        buttons: NxtButtons,
        on_press: Callable[[Button], None],
        poll_interval: float,
        stop_on: Button | None,
    ) -> None:
        if poll_interval <= 0:
            raise ValueError("poll_interval must be greater than zero")

        self._buttons = buttons
        self._on_press = on_press
        self._poll_interval = poll_interval
        self._stop_on = stop_on
        self._stop_event = Event()
        self._thread = Thread(target=self._poll, name="NXT button monitor")
        self._error: Exception | None = None

    @property
    def is_running(self) -> bool:
        return self._thread.is_alive()

    def start(self) -> None:
        self._thread.start()

    def join(self, timeout: float | None = None) -> None:
        self._thread.join(timeout)
        if self._thread.is_alive():
            return

        error = self._error
        self._error = None
        if error is not None:
            raise error

    def stop(self) -> None:
        self._stop_event.set()
        if current_thread() is self._thread:
            raise RuntimeError("button monitor cannot join itself")
        self.join()

    def _poll(self) -> None:
        previously_pressed: set[Button] = set()
        try:
            while not self._stop_event.is_set():
                for button in Button:
                    if self._stop_event.is_set():
                        return

                    is_pressed = self._buttons.is_pressed(button)
                    if is_pressed and button not in previously_pressed:
                        self._on_press(button)
                        if button is self._stop_on:
                            return

                    if is_pressed:
                        previously_pressed.add(button)
                    else:
                        previously_pressed.discard(button)

                self._stop_event.wait(self._poll_interval)
        except Exception as error:
            self._error = error

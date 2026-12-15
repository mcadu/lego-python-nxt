from collections.abc import Callable
from enum import IntEnum
from threading import Event, Thread, current_thread

from nxt.brick import Brick
from nxt.telegram import Opcode, Telegram


class Button(IntEnum):
    ESCAPE = 0
    RIGHT = 1
    LEFT = 2
    ENTER = 3


class NxtButtons:
    def __init__(self, brick: Brick) -> None:
        self._brick = brick
        self._monitor: ButtonMonitor | None = None

    def is_pressed(self, button: Button) -> bool:
        command = Telegram(Opcode.DIRECT_GET_BUTTON_STATE)
        command.add_u8(button.value)
        command.add_bool(False)
        # nxt-python has no public helper for the GET_BUTTON_STATE command.
        reply = self._brick._cmd(command)
        reply_button_number = reply.parse_u8()
        if reply_button_number != button.value:
            raise RuntimeError("NXT returned the state for a different button")
        is_pressed = reply.parse_bool()
        reply.parse_u16()
        return is_pressed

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

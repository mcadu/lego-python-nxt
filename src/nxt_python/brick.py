from contextlib import ExitStack
from threading import Lock
from types import TracebackType
from typing import TYPE_CHECKING, Self

import nxt.locator
from nxt.brick import Brick as NxtTransport

from .buttons import NxtButtons
from .lcd import BrickLCD

if TYPE_CHECKING:
    from .motors import Motor
    from .sensors import Sensor


class NxtBrick:
    def __init__(self, transport: NxtTransport) -> None:
        self._transport = transport
        self._sensor_lock = Lock()
        self._motor_lock = Lock()
        self._closed = False
        self._sensors: list[Sensor[object]] = []
        self._motors: list[Motor] = []
        module_search_lock = Lock()
        self.lcd = BrickLCD(transport, module_search_lock)
        self.buttons = NxtButtons(transport, module_search_lock)

    @property
    def sensors(self) -> tuple["Sensor[object]", ...]:
        with self._sensor_lock:
            return tuple(self._sensors)

    @property
    def motors(self) -> tuple["Motor", ...]:
        with self._motor_lock:
            return tuple(self._motors)

    def _register_sensor(self, sensor: "Sensor[object]") -> None:
        with self._sensor_lock:
            if self._closed:
                raise RuntimeError("brick is closed")
            if any(existing.port == sensor.port for existing in self._sensors):
                raise ValueError(f"sensor port {sensor.port.name} is already in use")
            self._sensors.append(sensor)

    def _register_motor(self, motor: "Motor") -> None:
        with self._motor_lock:
            if self._closed:
                raise RuntimeError("brick is closed")
            if any(existing.port == motor.port for existing in self._motors):
                raise ValueError(f"motor port {motor.port.name} is already in use")
            self._motors.append(motor)

    @classmethod
    def find(cls, name: str = "NXT") -> Self:
        return cls(nxt.locator.find(name=name))

    def close(self) -> None:
        self.__exit__(None, None, None)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        with self._sensor_lock:
            if self._closed:
                return
            self._closed = True
            sensors = tuple(self._sensors)
        with self._motor_lock:
            motors = tuple(self._motors)
        with ExitStack() as stack:
            stack.callback(self._transport.__exit__, exc_type, exc_value, traceback)
            stack.callback(self.buttons.stop_monitoring)
            for sensor in sensors:
                stack.callback(sensor.stop)
            for motor in motors:
                stack.callback(motor.stop)

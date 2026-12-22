from collections.abc import Callable
from math import isfinite
from threading import Event, Lock, Thread, current_thread
from typing import TYPE_CHECKING, Generic, Protocol, TypeVar

from nxt.brick import Brick
from nxt.sensor import Port
from nxt.sensor import generic

if TYPE_CHECKING:
    from .brick import NxtBrick


Reading = TypeVar("Reading", covariant=True)


class SensorReader(Protocol[Reading]):
    def get_sample(self) -> Reading: ...


class Sensor(Generic[Reading]):
    _driver: Callable[[Brick, Port], SensorReader[Reading]]
    unit = ""

    def __init__(
        self, brick: "NxtBrick", port: Port, poll_interval: float = 0.1
    ) -> None:
        if not isinstance(port, Port):
            raise ValueError("port must be a nxt.sensor.Port")
        if not isfinite(poll_interval) or poll_interval <= 0:
            raise ValueError("poll_interval must be finite and greater than zero")
        self._brick = brick
        self.port = port
        self._poll_interval = poll_interval
        self._lock = Lock()
        self._lifecycle_lock = Lock()
        self._stop_event = Event()
        self._thread: Thread | None = None
        self._value: Reading | None = None
        self._error: Exception | None = None
        brick._register_sensor(self)

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    @property
    def value(self) -> Reading | None:
        with self._lock:
            self._raise_error()
            return self._value

    def run(self) -> None:
        """Start polling in a background thread and return immediately."""
        with self._lifecycle_lock, self._brick._sensor_lock:
            if self._brick._closed:
                raise RuntimeError("brick is closed")
            with self._lock:
                if self._thread is not None and self._thread.is_alive():
                    raise RuntimeError("sensor is already running")
                self._raise_error()
                reader = self._driver(self._brick._transport, self.port)
                self._stop_event.clear()
                self._value = None
                thread = Thread(
                    target=self._poll,
                    args=(reader,),
                    name=f"NXT {type(self).__name__} {self.port.name}",
                )
                thread.start()
                self._thread = thread

    def join(self, timeout: float | None = None) -> None:
        with self._lock:
            thread = self._thread
        if thread is None:
            return
        if thread is current_thread():
            raise RuntimeError("sensor cannot join its own thread")
        thread.join(timeout)
        if not thread.is_alive():
            with self._lock:
                self._raise_error()

    def stop(self) -> None:
        with self._lifecycle_lock:
            self._stop_event.set()
            self.join()

    def _raise_error(self) -> None:
        error = self._error
        self._error = None
        if error is not None:
            raise error

    def _poll(self, reader: SensorReader[Reading]) -> None:
        try:
            while not self._stop_event.is_set():
                value = reader.get_sample()
                with self._lock:
                    self._value = value
                self._stop_event.wait(self._poll_interval)
        except Exception as error:
            with self._lock:
                self._error = error


class TouchSensor(Sensor[bool]):
    _driver = generic.Touch


class LightSensor(Sensor[int]):
    _driver = generic.Light


class SoundSensor(Sensor[int]):
    _driver = generic.Sound


class UltrasonicSensor(Sensor[int]):
    _driver = generic.Ultrasonic
    unit = " cm"


class ColorSensor(Sensor[generic.Color.DetectedColor]):
    _driver = generic.Color


class TemperatureSensor(Sensor[float]):
    _driver = generic.Temperature
    unit = " C"

from typing import TYPE_CHECKING

from nxt.motor import BaseMotor, Motor as UpstreamMotor, Port as MotorPort

if TYPE_CHECKING:
    from .brick import NxtBrick


class Motor:
    _driver = UpstreamMotor

    def __init__(self, brick: "NxtBrick", port: MotorPort) -> None:
        if not isinstance(port, MotorPort):
            raise ValueError("port must be an nxt.motor.Port")
        self._brick = brick
        self.port = port
        self._motor: BaseMotor = self._driver(brick._transport, port)
        brick._register_motor(self)

    def run(self, power: int = 100, regulated: bool = False) -> None:
        self._motor.run(power=power, regulated=regulated)

    def brake(self) -> None:
        self._motor.brake()

    def idle(self) -> None:
        self._motor.idle()

    def stop(self) -> None:
        self.idle()

    def weak_turn(self, power: int, tacho_units: int) -> None:
        self._motor.weak_turn(power, tacho_units)

    def turn(
        self,
        power: int,
        tacho_units: int,
        brake: bool = True,
        timeout: float = 1,
    ) -> None:
        self._motor.turn(power, tacho_units, brake=brake, timeout=timeout)

    def reset_position(self, relative: bool) -> None:
        self._motor.reset_position(relative)

    def get_tacho(self) -> object:
        return self._motor.get_tacho()


__all__ = ["Motor", "MotorPort"]

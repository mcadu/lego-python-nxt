import unittest
from unittest.mock import MagicMock, patch

from nxt.motor import Port as MotorPort

from nxt_python import Motor, NxtBrick


class MotorTests(unittest.TestCase):
    def test_motor_uses_upstream_motor_and_brick_registration(self) -> None:
        transport = MagicMock()
        brick = NxtBrick(transport)
        upstream = MagicMock()

        with patch.object(Motor, "_driver", return_value=upstream):
            motor = Motor(brick, MotorPort.A)
            motor.run(power=75, regulated=True)
            motor.brake()
            motor.turn(power=-60, tacho_units=180, brake=False, timeout=2)
            motor.reset_position(relative=True)
            motor.get_tacho()

        upstream.run.assert_called_once_with(power=75, regulated=True)
        upstream.brake.assert_called_once_with()
        upstream.turn.assert_called_once_with(
            -60, 180, brake=False, timeout=2
        )
        upstream.reset_position.assert_called_once_with(True)
        upstream.get_tacho.assert_called_once_with()
        self.assertEqual(brick.motors, (motor,))
        brick.close()

    def test_duplicate_and_invalid_motor_ports(self) -> None:
        brick = NxtBrick(MagicMock())
        with patch.object(Motor, "_driver", return_value=MagicMock()):
            Motor(brick, MotorPort.A)
            with self.assertRaisesRegex(ValueError, "already in use"):
                Motor(brick, MotorPort.A)
            with self.assertRaisesRegex(ValueError, "port"):
                Motor(brick, 1)
        brick.close()
        with patch.object(Motor, "_driver", return_value=MagicMock()):
            with self.assertRaisesRegex(RuntimeError, "closed"):
                Motor(brick, MotorPort.B)

    def test_close_stops_motor_before_transport_closes(self) -> None:
        transport = MagicMock()
        brick = NxtBrick(transport)
        upstream = MagicMock()

        transport.__exit__.side_effect = lambda *_: upstream.idle.assert_called_once_with()
        with patch.object(Motor, "_driver", return_value=upstream):
            motor = Motor(brick, MotorPort.C)
            brick.close()

        self.assertEqual(brick.motors, (motor,))
        upstream.idle.assert_called_once_with()
        transport.__exit__.assert_called_once_with(None, None, None)


if __name__ == "__main__":
    unittest.main()

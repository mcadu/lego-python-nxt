import unittest
from unittest.mock import MagicMock, patch

from nxt.telegram import Opcode, Telegram

from nxt_python import BrickLCD, Button, NxtBrick, NxtButtons


class NxtButtonsTests(unittest.TestCase):
    def test_is_pressed_sends_button_command_and_reads_reply(self) -> None:
        button = Button.LEFT
        reply = Telegram(
            Opcode.DIRECT_GET_BUTTON_STATE,
            pkt=bytes(
                (
                    Telegram.TYPE_REPLY,
                    Opcode.DIRECT_GET_BUTTON_STATE.value,
                    0,
                    button.value,
                    1,
                    0,
                    0,
                )
            ),
        )
        reply.check_status()
        transport = MagicMock()
        transport._cmd.return_value = reply

        self.assertTrue(NxtButtons(transport).is_pressed(button))

        command = transport._cmd.call_args.args[0]
        self.assertEqual(
            command.to_bytes(),
            bytes(
                (
                    Telegram.TYPE_DIRECT,
                    Opcode.DIRECT_GET_BUTTON_STATE.value,
                    button.value,
                    0,
                )
            ),
        )

    def test_is_pressed_rejects_reply_for_another_button(self) -> None:
        reply = Telegram(
            Opcode.DIRECT_GET_BUTTON_STATE,
            pkt=bytes(
                (
                    Telegram.TYPE_REPLY,
                    Opcode.DIRECT_GET_BUTTON_STATE.value,
                    0,
                    Button.ESCAPE.value,
                    0,
                    0,
                    0,
                )
            ),
        )
        reply.check_status()
        transport = MagicMock()
        transport._cmd.return_value = reply

        with self.assertRaisesRegex(RuntimeError, "different button"):
            NxtButtons(transport).is_pressed(Button.RIGHT)

    def test_monitor_reports_button_press_edges_until_stop_button(self) -> None:
        buttons = NxtButtons(MagicMock())
        pressed: list[Button] = []

        with patch.object(
            buttons,
            "is_pressed",
            side_effect=[False, True, False, False, True],
        ):
            monitor = buttons.start_monitoring(
                pressed.append,
                stop_on=Button.ESCAPE,
            )
            monitor.join(timeout=1)

        self.assertFalse(monitor.is_running)
        self.assertEqual(pressed, [Button.RIGHT, Button.ESCAPE])
        buttons.stop_monitoring()

    def test_monitor_propagates_polling_errors_when_joined(self) -> None:
        buttons = NxtButtons(MagicMock())
        pressed: list[Button] = []

        with patch.object(buttons, "is_pressed", side_effect=OSError("read failed")):
            monitor = buttons.start_monitoring(pressed.append)
            with self.assertRaisesRegex(OSError, "read failed"):
                monitor.join(timeout=1)

        buttons.stop_monitoring()


class NxtBrickTests(unittest.TestCase):
    @patch("nxt_python.brick.nxt.locator.find")
    def test_find_exposes_components_and_closes_transport(
        self, find: MagicMock
    ) -> None:
        transport = find.return_value

        brick = NxtBrick.find(name="NXT")

        find.assert_called_once_with(name="NXT")
        self.assertIsInstance(brick.lcd, BrickLCD)
        self.assertIsInstance(brick.buttons, NxtButtons)
        with brick as connected_brick:
            self.assertIs(connected_brick, brick)
        transport.__exit__.assert_called_once_with(None, None, None)

    def test_closing_brick_stops_button_monitor_before_transport(self) -> None:
        transport = MagicMock()
        brick = NxtBrick(transport)
        pressed: list[Button] = []

        with patch.object(brick.buttons, "is_pressed", return_value=False):
            monitor = brick.buttons.start_monitoring(pressed.append)
            brick.close()

        self.assertFalse(monitor.is_running)
        transport.__exit__.assert_called_once_with(None, None, None)


if __name__ == "__main__":
    unittest.main()

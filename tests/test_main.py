import unittest
from unittest.mock import MagicMock, patch

import nxt.locator

import main
from nxt_python import Button


class MainTests(unittest.TestCase):
    @patch("main.NxtBrick.find")
    def test_starts_button_monitor_and_writes_to_lcd(self, find: MagicMock) -> None:
        brick = find.return_value
        brick.__enter__.return_value = brick
        monitor = brick.buttons.start_monitoring.return_value

        main.main()

        find.assert_called_once_with(name="NXT")
        brick.buttons.start_monitoring.assert_called_once_with(
            main._report_button_press,
            stop_on=Button.ESCAPE,
        )
        brick.lcd.write_text.assert_called_once_with("Hello, NXT!")
        monitor.join.assert_called_once_with()
        brick.__exit__.assert_called_once_with(None, None, None)

    @patch("main.NxtBrick.find", side_effect=nxt.locator.BrickNotFoundError())
    def test_reports_missing_brick(self, find: MagicMock) -> None:
        with self.assertRaisesRegex(SystemExit, "NXT brick not found"):
            main.main()
        find.assert_called_once_with(name="NXT")

    @patch("main.NxtBrick.find")
    def test_closes_connection_when_write_fails(self, find: MagicMock) -> None:
        brick = find.return_value
        brick.__enter__.return_value = brick
        brick.lcd.write_text.side_effect = OSError("write failed")

        with self.assertRaisesRegex(OSError, "write failed"):
            main.main()

        brick.buttons.start_monitoring.assert_called_once()
        brick.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()

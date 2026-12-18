import unittest
from unittest.mock import MagicMock, patch

import nxt.locator

import main


class MainTests(unittest.TestCase):
    @patch("main.BrickViewer")
    @patch("main.NxtBrick.find")
    def test_writes_to_lcd_and_runs_viewer(
        self, find: MagicMock, viewer: MagicMock
    ) -> None:
        brick = find.return_value
        brick.__enter__.return_value = brick

        main.main()

        find.assert_called_once_with(name="NXT")
        brick.lcd.write_text.assert_called_once_with("Hello, NXT!")
        viewer.assert_called_once_with(brick)
        viewer.return_value.run.assert_called_once_with()
        brick.__exit__.assert_called_once_with(None, None, None)

    @patch("main.NxtBrick.find", side_effect=nxt.locator.BrickNotFoundError())
    def test_reports_missing_brick(self, find: MagicMock) -> None:
        with self.assertRaisesRegex(SystemExit, "NXT brick not found"):
            main.main()
        find.assert_called_once_with(name="NXT")

    @patch("main.BrickViewer")
    @patch("main.NxtBrick.find")
    def test_closes_connection_when_write_fails(
        self, find: MagicMock, viewer: MagicMock
    ) -> None:
        brick = find.return_value
        brick.__enter__.return_value = brick
        brick.lcd.write_text.side_effect = OSError("write failed")

        with self.assertRaisesRegex(OSError, "write failed"):
            main.main()

        viewer.assert_not_called()
        brick.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()

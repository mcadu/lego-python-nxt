import unittest
from unittest.mock import MagicMock, patch

import nxt.locator

import main


class MainTests(unittest.TestCase):
    @patch("main.LcdDisplay")
    @patch("main.nxt.locator.find")
    def test_writes_to_found_brick_and_closes_connection(
        self, find: MagicMock, display_class: MagicMock
    ) -> None:
        brick = find.return_value
        brick.__enter__.return_value = brick

        main.main()

        find.assert_called_once_with(name="NXT")
        display_class.return_value.write_text.assert_called_once_with(
            brick, "Hello, NXT!"
        )
        brick.__exit__.assert_called_once_with(None, None, None)

    @patch("main.nxt.locator.find", side_effect=nxt.locator.BrickNotFoundError())
    def test_reports_missing_brick(self, find: MagicMock) -> None:
        with self.assertRaisesRegex(SystemExit, "NXT brick not found"):
            main.main()

    @patch("main.LcdDisplay")
    @patch("main.nxt.locator.find")
    def test_closes_connection_when_write_fails(
        self, find: MagicMock, display_class: MagicMock
    ) -> None:
        brick = find.return_value
        brick.__enter__.return_value = brick
        display_class.return_value.write_text.side_effect = OSError("write failed")

        with self.assertRaisesRegex(OSError, "write failed"):
            main.main()

        brick.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()

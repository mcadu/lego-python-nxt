import unittest
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import MagicMock, patch

from nxt_python import BrickLCD, Button, NxtBrick, NxtButtons


class NxtButtonsTests(unittest.TestCase):
    def test_is_pressed_reads_state_and_caches_module(self) -> None:
        transport = MagicMock()
        transport.find_modules.return_value = [("Button.mod", 123, 0, 36)]
        transport.read_io_map.side_effect = [(123, b"\x81"), (123, b"\x01")]
        buttons = NxtButtons(transport)

        self.assertTrue(buttons.is_pressed(Button.LEFT))
        self.assertFalse(buttons.is_pressed(Button.RIGHT))

        transport.find_modules.assert_called_once_with("Button.mod")
        self.assertEqual(
            transport.read_io_map.call_args_list,
            [unittest.mock.call(123, 34, 1), unittest.mock.call(123, 33, 1)],
        )

    def test_is_pressed_rejects_invalid_module_or_reply(self) -> None:
        transport = MagicMock()
        for modules, reply, error in [
            ([], None, LookupError),
            ([("Button.mod", 123, 0, 35)], None, RuntimeError),
            ([("Button.mod", 123, 0, 36)], (456, b"\x80"), OSError),
            ([("Button.mod", 123, 0, 36)], (123, b""), OSError),
        ]:
            with self.subTest(modules=modules, reply=reply):
                transport.find_modules.return_value = modules
                transport.read_io_map.return_value = reply
                with self.assertRaises(error):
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

    def test_button_and_display_module_searches_do_not_overlap(self) -> None:
        transport = MagicMock()
        button_search_started = Event()
        release_button_search = Event()
        display_task_started = Event()
        display_search_started = Event()

        def find_modules(pattern: str) -> Iterator[tuple[str, int, int, int]]:
            if pattern == "Button.mod":
                button_search_started.set()
                if not release_button_search.wait(2):
                    raise TimeoutError("button search was not released")
                return iter([("Button.mod", 123, 0, 36)])
            display_search_started.set()
            return iter([("Display.mod", 456, 0, 2048)])

        transport.find_modules.side_effect = find_modules
        transport.read_io_map.return_value = (123, b"\x00")
        transport.write_io_map.side_effect = lambda module, offset, data: (
            module,
            len(data),
        )
        brick = NxtBrick(transport)

        def clear_display() -> None:
            display_task_started.set()
            brick.lcd.clear()

        with ThreadPoolExecutor(max_workers=2) as executor:
            button_result = executor.submit(brick.buttons.is_pressed, Button.ESCAPE)
            try:
                self.assertTrue(button_search_started.wait(1))
                display_result = executor.submit(clear_display)
                self.assertTrue(display_task_started.wait(1))
                self.assertFalse(display_search_started.wait(0.1))
            finally:
                release_button_search.set()
            self.assertFalse(button_result.result(timeout=2))
            display_result.result(timeout=2)
        self.assertTrue(display_search_started.is_set())


if __name__ == "__main__":
    unittest.main()

import unittest
from queue import Queue
from unittest.mock import MagicMock, patch

from nxt_python import Button, NxtBrick, Port, TouchSensor
from nxt_python.lcd import LCD_HEIGHT, LCD_WIDTH
from nxt_python.viewer import (
    BrickSnapshot,
    BrickViewer,
    SensorSnapshot,
    framebuffer_to_pgm,
    read_snapshot,
)


class ViewerTests(unittest.TestCase):
    def test_converts_framebuffer_bits_to_pixels(self) -> None:
        framebuffer = bytearray(LCD_WIDTH * LCD_HEIGHT // 8)
        framebuffer[0] = 0b10  # x=0, y=1
        framebuffer[LCD_WIDTH + 2] = 0b1  # x=2, y=8

        header, pixels = framebuffer_to_pgm(bytes(framebuffer)).split(b"\n", 1)

        self.assertEqual(header, b"P5 100 64 255")
        self.assertEqual(len(pixels), LCD_WIDTH * LCD_HEIGHT)
        self.assertEqual(pixels[1 * LCD_WIDTH + 0], 0)
        self.assertEqual(pixels[8 * LCD_WIDTH + 2], 0)
        self.assertEqual(pixels[0], 255)
        self.assertEqual(pixels.count(0), 2)

    def test_snapshot_contains_framebuffer_and_pressed_buttons(self) -> None:
        brick = MagicMock()
        brick.lcd.read_framebuffer.return_value = b"fb"
        brick.buttons.is_pressed.side_effect = lambda button: button in (
            Button.ENTER,
            Button.LEFT,
        )

        snapshot = read_snapshot(brick)

        self.assertEqual(snapshot.framebuffer, b"fb")
        self.assertEqual(snapshot.pressed, {Button.ENTER, Button.LEFT})

    def test_snapshot_includes_registered_sensors(self) -> None:
        brick = MagicMock()
        brick.lcd.read_framebuffer.return_value = b"fb"
        brick.buttons.is_pressed.return_value = False
        sensor_brick = NxtBrick(MagicMock())
        sensor = TouchSensor(sensor_brick, Port.S1)
        brick.sensors = (sensor,)

        snapshot = read_snapshot(brick)

        self.assertEqual(len(snapshot.sensors), 1)
        self.assertEqual(snapshot.sensors[0].label, "S1 TouchSensor")
        self.assertEqual(snapshot.sensors[0].reading, "Stopped")
        sensor_brick.close()

    def test_refresh_adds_and_updates_sensor_labels(self) -> None:
        viewer = BrickViewer.__new__(BrickViewer)
        viewer._root = MagicMock()
        viewer._button_labels = {button: MagicMock() for button in Button}
        viewer._lcd = MagicMock()
        viewer._sensor_frame = MagicMock()
        viewer._sensor_labels = {}
        viewer._snapshots = Queue()
        viewer._error = None
        framebuffer = bytes(LCD_WIDTH * LCD_HEIGHT // 8)

        with patch("nxt_python.viewer.tk.PhotoImage"), patch(
            "nxt_python.viewer.tk.Label"
        ) as label:
            for reading in ("Waiting", "Pressed"):
                viewer._snapshots.put(
                    BrickSnapshot(
                        framebuffer,
                        frozenset(),
                        (SensorSnapshot(Port.S1, "S1 TouchSensor", reading),),
                    )
                )
                viewer._refresh()

        label.assert_called_once_with(viewer._sensor_frame, anchor="w")
        viewer._sensor_frame.pack.assert_called_once()
        self.assertEqual(label.return_value.configure.call_count, 2)
        label.return_value.configure.assert_called_with(text="S1 TouchSensor: Pressed")


if __name__ == "__main__":
    unittest.main()

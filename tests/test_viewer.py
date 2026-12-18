import unittest
from unittest.mock import MagicMock

from nxt_python import Button
from nxt_python.lcd import LCD_HEIGHT, LCD_WIDTH
from nxt_python.viewer import framebuffer_to_pgm, read_snapshot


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


if __name__ == "__main__":
    unittest.main()

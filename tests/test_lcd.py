import unittest

from PIL import Image

from nxt_python.lcd import (
    DISPLAY_BUFFER_OFFSET,
    DISPLAY_BUFFER_SIZE,
    DISPLAY_MODULE,
    LcdDisplay,
    _encode_framebuffer,
)


class RecordingIOMap:
    def __init__(self) -> None:
        self.writes: list[tuple[str, int, bytes]] = []

    def write_io_map(self, module_name: str, offset: int, data: bytes) -> None:
        self.writes.append((module_name, offset, data))


class LcdDisplayTests(unittest.TestCase):
    def test_write_text_sends_rendered_full_framebuffer(self) -> None:
        io_map = RecordingIOMap()
        display = LcdDisplay(io_map)

        display.write_text("NXT", x=4, y=2)

        self.assertEqual(len(io_map.writes), 1)
        module_name, offset, data = io_map.writes[0]
        self.assertEqual((module_name, offset), (DISPLAY_MODULE, DISPLAY_BUFFER_OFFSET))
        self.assertEqual(len(data), DISPLAY_BUFFER_SIZE)
        self.assertTrue(any(data))

    def test_clear_writes_a_blank_framebuffer(self) -> None:
        io_map = RecordingIOMap()

        LcdDisplay(io_map).clear()

        self.assertEqual(
            io_map.writes,
            [(DISPLAY_MODULE, DISPLAY_BUFFER_OFFSET, bytes(DISPLAY_BUFFER_SIZE))],
        )

    def test_framebuffer_uses_vertical_eight_pixel_strips(self) -> None:
        image = Image.new("1", (100, 64), 1)
        image.putpixel((2, 3), 0)
        image.putpixel((2, 8), 0)

        framebuffer = _encode_framebuffer(image)

        self.assertEqual(framebuffer[2], 1 << 3)
        self.assertEqual(framebuffer[100 + 2], 1)
        self.assertEqual(len(framebuffer), DISPLAY_BUFFER_SIZE)

    def test_write_text_rejects_coordinates_outside_display(self) -> None:
        io_map = RecordingIOMap()
        display = LcdDisplay(io_map)

        for x, y in ((-1, 0), (100, 0), (0, -1), (0, 64)):
            with self.subTest(x=x, y=y):
                with self.assertRaises(ValueError):
                    display.write_text("NXT", x=x, y=y)

        self.assertEqual(io_map.writes, [])


if __name__ == "__main__":
    unittest.main()

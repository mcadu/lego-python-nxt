import unittest
from collections.abc import Iterator
from unittest.mock import patch

from PIL import Image

from nxt_python.lcd import (
    DISPLAY_BUFFER_OFFSET,
    DISPLAY_BUFFER_SIZE,
    DISPLAY_MODULE_FILENAME,
    IO_MAP_WRITE_CHUNK_SIZE,
    BrickLCD,
    LcdDisplay,
    NxtLcdIOMapAdapter,
    _encode_framebuffer,
)


class FakeBrick:
    def __init__(
        self,
        modules: list[tuple[str, int, int, int]] | None = None,
        short_write: bool = False,
    ) -> None:
        self.modules = (
            modules if modules is not None else [("Display.mod", 42, 9000, 2048)]
        )
        self.short_write = short_write
        self.module_searches: list[str] = []
        self.writes: list[tuple[int, int, bytes]] = []
        self.framebuffer = bytearray(DISPLAY_BUFFER_SIZE)
        self.reads: list[tuple[int, int, int]] = []

    def find_modules(
        self, pattern: str = "*.*"
    ) -> Iterator[tuple[str, int, int, int]]:
        self.module_searches.append(pattern)
        return iter(self.modules)

    def write_io_map(self, mod_id: int, offset: int, data: bytes) -> tuple[int, int]:
        self.writes.append((mod_id, offset, data))
        written = len(data) - 1 if self.short_write else len(data)
        start = offset - DISPLAY_BUFFER_OFFSET
        self.framebuffer[start : start + written] = data[:written]
        return mod_id, written

    def read_io_map(self, mod_id: int, offset: int, size: int) -> tuple[int, bytes]:
        self.reads.append((mod_id, offset, size))
        start = offset - DISPLAY_BUFFER_OFFSET
        return mod_id, bytes(self.framebuffer[start : start + size])


class LcdDisplayTests(unittest.TestCase):
    def test_bound_lcd_writes_text_without_repassing_brick(self) -> None:
        brick = FakeBrick()

        BrickLCD(brick).write_text("NXT", x=4, y=2)

        self.assertEqual(brick.module_searches, [DISPLAY_MODULE_FILENAME])
        self.assertEqual(sum(len(data) for _, _, data in brick.writes), DISPLAY_BUFFER_SIZE)

    def test_write_text_uses_brick_module_and_splits_framebuffer(self) -> None:
        brick = FakeBrick()

        LcdDisplay().write_text(brick, "NXT", x=4, y=2)

        self.assertEqual(brick.module_searches, [DISPLAY_MODULE_FILENAME])
        self.assertEqual(sum(len(data) for _, _, data in brick.writes), DISPLAY_BUFFER_SIZE)
        self.assertTrue(all(len(data) <= IO_MAP_WRITE_CHUNK_SIZE for _, _, data in brick.writes))
        self.assertEqual(brick.writes[0][1], DISPLAY_BUFFER_OFFSET)
        self.assertTrue(any(any(data) for _, _, data in brick.writes))

    def test_adapter_caches_module_lookup_for_repeated_writes(self) -> None:
        brick = FakeBrick()
        adapter = NxtLcdIOMapAdapter(brick)

        adapter.write_io_map("Display", DISPLAY_BUFFER_OFFSET, bytes(64))
        adapter.write_io_map("Display", DISPLAY_BUFFER_OFFSET, bytes(64))

        self.assertEqual(brick.module_searches, [DISPLAY_MODULE_FILENAME])
        self.assertEqual(len(brick.writes), 4)

    def test_clear_writes_a_blank_framebuffer(self) -> None:
        brick = FakeBrick()

        LcdDisplay().clear(brick)

        self.assertEqual(sum(len(data) for _, _, data in brick.writes), DISPLAY_BUFFER_SIZE)
        self.assertTrue(all(not any(data) for _, _, data in brick.writes))

    def test_read_framebuffer_reads_written_bytes_from_brick(self) -> None:
        brick = FakeBrick()
        lcd = BrickLCD(brick)
        lcd.write_text("NXT")
        expected = bytes(brick.framebuffer)
        self.assertTrue(any(expected))

        self.assertEqual(lcd.read_framebuffer(), expected)
        self.assertEqual(brick.module_searches, [DISPLAY_MODULE_FILENAME])
        self.assertEqual(sum(size for _, _, size in brick.reads), DISPLAY_BUFFER_SIZE)
        self.assertTrue(all(size <= 32 for _, _, size in brick.reads))

    def test_read_framebuffer_rejects_bad_responses(self) -> None:
        brick = FakeBrick()
        lcd = BrickLCD(brick)
        for response in ((42, b""), (99, bytes(32))):
            with self.subTest(response=response):
                with patch.object(brick, "read_io_map", return_value=response):
                    with self.assertRaisesRegex(OSError, "framebuffer chunk"):
                        lcd.read_framebuffer()

    def test_framebuffer_uses_vertical_eight_pixel_strips(self) -> None:
        image = Image.new("1", (100, 64), 1)
        image.putpixel((2, 3), 0)
        image.putpixel((2, 8), 0)

        framebuffer = _encode_framebuffer(image)

        self.assertEqual(framebuffer[2], 1 << 3)
        self.assertEqual(framebuffer[100 + 2], 1)
        self.assertEqual(len(framebuffer), DISPLAY_BUFFER_SIZE)

    def test_missing_display_module_is_reported(self) -> None:
        brick = FakeBrick(modules=[])

        with self.assertRaises(LookupError):
            LcdDisplay().clear(brick)

    def test_short_io_map_write_is_reported(self) -> None:
        brick = FakeBrick(short_write=True)

        with self.assertRaises(OSError):
            LcdDisplay().clear(brick)

    def test_write_text_rejects_coordinates_outside_display(self) -> None:
        brick = FakeBrick()
        display = LcdDisplay()

        for x, y in ((-1, 0), (100, 0), (0, -1), (0, 64)):
            with self.subTest(x=x, y=y):
                with self.assertRaises(ValueError):
                    display.write_text(brick, "NXT", x=x, y=y)

        self.assertEqual(brick.module_searches, [])
        self.assertEqual(brick.writes, [])


if __name__ == "__main__":
    unittest.main()

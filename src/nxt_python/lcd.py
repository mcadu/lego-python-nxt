from typing import Protocol

from PIL import Image, ImageDraw, ImageFont


LCD_WIDTH = 100
LCD_HEIGHT = 64
DISPLAY_MODULE = "Display"
DISPLAY_BUFFER_OFFSET = 119
DISPLAY_BUFFER_SIZE = LCD_WIDTH * LCD_HEIGHT // 8


class IOMapWriter(Protocol):
    def write_io_map(self, module_name: str, offset: int, data: bytes) -> None:
        """Write bytes to a firmware module's I/O map."""


class LcdDisplay:
    def __init__(self, io_map: IOMapWriter) -> None:
        self._io_map = io_map
        self._font = ImageFont.load_default(size=8)

    def clear(self) -> None:
        self._io_map.write_io_map(
            DISPLAY_MODULE,
            DISPLAY_BUFFER_OFFSET,
            bytes(DISPLAY_BUFFER_SIZE),
        )

    def write_text(self, text: str, x: int = 0, y: int = 0) -> None:
        if not 0 <= x < LCD_WIDTH:
            raise ValueError(f"x must be between 0 and {LCD_WIDTH - 1}")
        if not 0 <= y < LCD_HEIGHT:
            raise ValueError(f"y must be between 0 and {LCD_HEIGHT - 1}")

        image = Image.new("1", (LCD_WIDTH, LCD_HEIGHT), 1)
        ImageDraw.Draw(image).multiline_text(
            (x, y),
            text,
            font=self._font,
            fill=0,
            anchor="lt",
            spacing=0,
        )
        self._io_map.write_io_map(
            DISPLAY_MODULE,
            DISPLAY_BUFFER_OFFSET,
            _encode_framebuffer(image),
        )


def _encode_framebuffer(image: Image.Image) -> bytes:
    pixels = image.load()
    framebuffer = bytearray(DISPLAY_BUFFER_SIZE)

    for page in range(LCD_HEIGHT // 8):
        for x in range(LCD_WIDTH):
            value = 0
            for bit in range(8):
                if pixels[x, page * 8 + bit] == 0:
                    value |= 1 << bit
            framebuffer[page * LCD_WIDTH + x] = value

    return bytes(framebuffer)

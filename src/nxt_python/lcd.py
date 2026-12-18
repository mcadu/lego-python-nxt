from collections.abc import Iterator
from threading import Lock
from typing import Protocol

from PIL import Image, ImageDraw, ImageFont


LCD_WIDTH = 100
LCD_HEIGHT = 64
DISPLAY_MODULE = "Display"
DISPLAY_MODULE_FILENAME = "Display.mod"
DISPLAY_BUFFER_OFFSET = 119
DISPLAY_BUFFER_SIZE = LCD_WIDTH * LCD_HEIGHT // 8
IO_MAP_WRITE_CHUNK_SIZE = 32
IO_MAP_READ_CHUNK_SIZE = 32


class BrickIOMapAPI(Protocol):
    def find_modules(
        self, pattern: str = "*.*"
    ) -> Iterator[tuple[str, int, int, int]]: ...

    def write_io_map(
        self, mod_id: int, offset: int, data: bytes
    ) -> tuple[int, int]: ...

    def read_io_map(
        self, mod_id: int, offset: int, size: int
    ) -> tuple[int, bytes]: ...


class IOMapWriter(Protocol):
    def write_io_map(self, module_name: str, offset: int, data: bytes) -> None:
        """Write bytes to a firmware module's I/O map."""


class NxtLcdIOMapAdapter:
    def __init__(
        self, brick: BrickIOMapAPI, module_search_lock: Lock | None = None
    ) -> None:
        self._brick = brick
        with module_search_lock or Lock():
            modules = [
                (module_id, io_map_size)
                for name, module_id, _, io_map_size in brick.find_modules(
                    DISPLAY_MODULE_FILENAME
                )
                if name.casefold() == DISPLAY_MODULE_FILENAME.casefold()
            ]
        if not modules:
            raise LookupError(f"NXT module {DISPLAY_MODULE_FILENAME!r} was not found")
        if len(modules) > 1:
            raise RuntimeError(f"multiple {DISPLAY_MODULE_FILENAME!r} modules found")

        self._module_id, io_map_size = modules[0]
        if DISPLAY_BUFFER_OFFSET + DISPLAY_BUFFER_SIZE > io_map_size:
            raise RuntimeError("Display I/O map is too small for the LCD framebuffer")

    def write_io_map(self, module_name: str, offset: int, data: bytes) -> None:
        if module_name != DISPLAY_MODULE:
            raise ValueError(f"unsupported I/O-map module: {module_name}")
        if (
            offset < DISPLAY_BUFFER_OFFSET
            or offset + len(data) > DISPLAY_BUFFER_OFFSET + DISPLAY_BUFFER_SIZE
        ):
            raise ValueError("write is outside the LCD framebuffer")

        for start in range(0, len(data), IO_MAP_WRITE_CHUNK_SIZE):
            chunk = data[start : start + IO_MAP_WRITE_CHUNK_SIZE]
            response_module_id, written_size = self._brick.write_io_map(
                self._module_id,
                offset + start,
                chunk,
            )
            if response_module_id != self._module_id or written_size != len(chunk):
                raise OSError("NXT did not write the complete LCD framebuffer chunk")

    def read_framebuffer(self) -> bytes:
        framebuffer = bytearray()
        for start in range(0, DISPLAY_BUFFER_SIZE, IO_MAP_READ_CHUNK_SIZE):
            size = min(IO_MAP_READ_CHUNK_SIZE, DISPLAY_BUFFER_SIZE - start)
            response_module_id, data = self._brick.read_io_map(
                self._module_id, DISPLAY_BUFFER_OFFSET + start, size
            )
            if response_module_id != self._module_id or len(data) != size:
                raise OSError("NXT did not return the complete LCD framebuffer chunk")
            framebuffer.extend(data)
        return bytes(framebuffer)


class LcdDisplay:
    def __init__(self, module_search_lock: Lock | None = None) -> None:
        self._font = ImageFont.load_default(size=8)
        self._brick: BrickIOMapAPI | None = None
        self._io_map: NxtLcdIOMapAdapter | None = None
        self._module_search_lock = module_search_lock or Lock()

    def clear(self, brick: BrickIOMapAPI) -> None:
        self._get_io_map(brick).write_io_map(
            DISPLAY_MODULE,
            DISPLAY_BUFFER_OFFSET,
            bytes(DISPLAY_BUFFER_SIZE),
        )

    def read_framebuffer(self, brick: BrickIOMapAPI) -> bytes:
        return self._get_io_map(brick).read_framebuffer()

    def write_text(
        self, brick: BrickIOMapAPI, text: str, x: int = 0, y: int = 0
    ) -> None:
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
        self._get_io_map(brick).write_io_map(
            DISPLAY_MODULE,
            DISPLAY_BUFFER_OFFSET,
            _encode_framebuffer(image),
        )

    def _get_io_map(self, brick: BrickIOMapAPI) -> NxtLcdIOMapAdapter:
        if self._brick is not brick or self._io_map is None:
            self._brick = brick
            self._io_map = NxtLcdIOMapAdapter(brick, self._module_search_lock)
        return self._io_map


class BrickLCD:
    def __init__(
        self, brick: BrickIOMapAPI, module_search_lock: Lock | None = None
    ) -> None:
        self._brick = brick
        self._display = LcdDisplay(module_search_lock)

    def clear(self) -> None:
        self._display.clear(self._brick)

    def read_framebuffer(self) -> bytes:
        """Read the current LCD framebuffer from the brick."""
        return self._display.read_framebuffer(self._brick)

    def write_text(self, text: str, x: int = 0, y: int = 0) -> None:
        self._display.write_text(self._brick, text, x=x, y=y)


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

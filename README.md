# lego-python-nxt

`LcdDisplay` writes text to the LEGO NXT's 100x64 monochrome LCD through the
`nxt` Brick API. It locates the firmware's `Display.mod` module and writes the
framebuffer through `Brick.write_io_map`, splitting it into small writes.

```python
import nxt.locator

from nxt_python import LcdDisplay

brick = nxt.locator.find(name="NXT")
if brick is None:
    raise RuntimeError("NXT brick not found")

lcd = LcdDisplay()
with brick:
    lcd.write_text(brick, "Hello, NXT!", x=0, y=0)
```

Coordinates start at the top-left. Each `write_text` call clears and redraws the
display; `lcd.clear(brick)` clears it. The LCD framebuffer is written to the
`Display.mod` I/O map at offset 119.
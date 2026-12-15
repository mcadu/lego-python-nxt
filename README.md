# nxt-python

`LcdDisplay` writes text to the LEGO NXT's 100x64 monochrome LCD through its
Display I/O map. It expects an I/O-map adapter implementing
`write_io_map(module_name, offset, data)`. The adapter is responsible for
transport-specific write limits and should raise an exception if a write fails.
This project does not yet include a Brick transport; pass an adapter from your
Brick implementation.

```python
from nxt_python import LcdDisplay

lcd = LcdDisplay(brick.io_map)
lcd.write_text("Hello, NXT!", x=0, y=0)
```

Coordinates start at the top-left. Each `write_text` call clears and redraws the
display; `lcd.clear()` clears it. The LCD framebuffer is written to the
`Display` module at I/O-map offset 119.
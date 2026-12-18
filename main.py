import nxt.locator

from nxt_python import Button, NxtBrick
from nxt_python.lcd import LCD_HEIGHT, LCD_WIDTH


def _report_button_press(button: Button) -> None:
    print(f"{button.name.title()} pressed.")


def _format_framebuffer(framebuffer: bytes) -> str:
    rows = []
    for y in range(LCD_HEIGHT):
        row = "".join(
            "#" if framebuffer[(y // 8) * LCD_WIDTH + x] & (1 << (y % 8)) else " "
            for x in range(LCD_WIDTH)
        )
        rows.append(f"|{row}|")
    border = "+" + "-" * LCD_WIDTH + "+"
    return "\n".join([border, *rows, border])


def main() -> None:
    print("Looking for NXT brick...")
    try:
        brick = NxtBrick.find(name="NXT")
    except nxt.locator.BrickNotFoundError as error:
        raise SystemExit(
            "NXT brick not found. Check its name, power, and connection."
        ) from error

    with brick:
        print("Connected. Starting button monitor...")
        monitor = brick.buttons.start_monitoring(
            _report_button_press,
            stop_on=Button.ESCAPE,
        )
        brick.lcd.write_text("Hello, NXT!")
        print("Text sent.")
        print("LCD framebuffer read from brick (# = dark pixel):")
        print(_format_framebuffer(brick.lcd.read_framebuffer()))
        print("Press Escape to stop.")
        monitor.join()


if __name__ == "__main__":
    main()

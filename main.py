import nxt.locator

from nxt_python import Button, NxtBrick


def _report_button_press(button: Button) -> None:
    print(f"{button.name.title()} pressed.")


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
        print("Press Escape to stop.")
        monitor.join()


if __name__ == "__main__":
    main()

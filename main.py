import nxt.locator

from nxt_python import LcdDisplay


def main() -> None:
    print("Looking for NXT brick...")
    try:
        brick = nxt.locator.find(name="NXT")
    except nxt.locator.BrickNotFoundError as error:
        raise SystemExit(
            "NXT brick not found. Check its name, power, and connection."
        ) from error

    with brick:
        print("Connected. Sending text to the LCD...")
        LcdDisplay().write_text(brick, "Hello, NXT!")
        print("Text sent.")


if __name__ == "__main__":
    main()

import nxt.locator

from nxt_python import NxtBrick
from nxt_python.viewer import BrickViewer


def main() -> None:
    print("Looking for NXT brick...")
    try:
        brick = NxtBrick.find(name="NXT")
    except nxt.locator.BrickNotFoundError as error:
        raise SystemExit(
            "NXT brick not found. Check its name, power, and connection."
        ) from error

    with brick:
        brick.lcd.write_text("Hello, NXT!")
        print("Text sent. Showing the viewer; press Escape on the brick or close the window to stop.")
        BrickViewer(brick).run()


if __name__ == "__main__":
    main()

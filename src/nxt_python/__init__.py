from .lcd import LcdDisplay, NxtLcdIOMapAdapter


def main() -> None:
    print("Hello from nxt-python!")


__all__ = ["LcdDisplay", "NxtLcdIOMapAdapter", "main"]

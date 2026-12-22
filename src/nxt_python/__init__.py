from .brick import NxtBrick
from .buttons import Button, ButtonMonitor, NxtButtons
from .lcd import BrickLCD, LcdDisplay, NxtLcdIOMapAdapter
from .sensors import (
    ColorSensor,
    LightSensor,
    Port,
    Sensor,
    SoundSensor,
    TemperatureSensor,
    TouchSensor,
    UltrasonicSensor,
)


def main() -> None:
    print("Hello from nxt-python!")


__all__ = [
    "BrickLCD",
    "Button",
    "ButtonMonitor",
    "ColorSensor",
    "LcdDisplay",
    "LightSensor",
    "NxtBrick",
    "NxtButtons",
    "NxtLcdIOMapAdapter",
    "Port",
    "Sensor",
    "SoundSensor",
    "TemperatureSensor",
    "TouchSensor",
    "UltrasonicSensor",
    "main",
]

from threading import Lock
from types import TracebackType
from typing import Self

import nxt.locator
from nxt.brick import Brick as NxtTransport

from .buttons import NxtButtons
from .lcd import BrickLCD


class NxtBrick:
    def __init__(self, transport: NxtTransport) -> None:
        self._transport = transport
        module_search_lock = Lock()
        self.lcd = BrickLCD(transport, module_search_lock)
        self.buttons = NxtButtons(transport, module_search_lock)

    @classmethod
    def find(cls, name: str = "NXT") -> Self:
        return cls(nxt.locator.find(name=name))

    def close(self) -> None:
        self.__exit__(None, None, None)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self.buttons.stop_monitoring()
        finally:
            self._transport.__exit__(exc_type, exc_value, traceback)

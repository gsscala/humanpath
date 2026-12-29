"""A stand-in for ``pyautogui`` that records movement on a virtual clock.

Lets libraries run their real movement code, sleeps included, instantly and without a
screen.
"""

from __future__ import annotations

import asyncio
import sys
import time
import types
from typing import NamedTuple

import numpy as np


class _Pair(NamedTuple):
    x: int
    y: int


class VirtualDesktop:
    def __init__(self) -> None:
        self.now = 0.0
        self.position = _Pair(0, 0)
        self.reports: list[tuple[float, int, int]] = []

    def install(self) -> None:
        """Replace ``pyautogui`` and every way of sleeping in this process."""
        module = types.ModuleType("pyautogui")
        module.PAUSE = 0.1
        module.MINIMUM_DURATION = 0.1
        module.MINIMUM_SLEEP = 0.05
        module.FAILSAFE = True
        module.size = lambda: _Pair(1920, 1080)
        module.position = lambda: self.position
        module.moveTo = self._move_to
        module.mouseDown = module.mouseUp = module.click = lambda *args, **kwargs: None
        self.module = module
        sys.modules["pyautogui"] = module
        time.sleep = self.sleep
        asyncio.sleep = self._sleep_async

    def sleep(self, seconds: float) -> None:
        self.now += float(seconds)

    async def _sleep_async(self, seconds: float, result=None):
        self.sleep(seconds)
        return result

    def _report(self, x: float, y: float) -> None:
        self.position = _Pair(int(x), int(y))
        self.reports.append((self.now, *self.position))

    def _move_to(self, x, y=None, duration=0.0, tween=None, **_) -> None:
        if y is None:
            x, y = x
        if duration > self.module.MINIMUM_DURATION:
            steps = max(self.module.size())
            if duration / steps < self.module.MINIMUM_SLEEP:
                steps = max(1, int(duration / self.module.MINIMUM_SLEEP))
            start = self.position
            for step in range(1, steps):
                self.sleep(duration / steps)
                share = step / steps
                self._report(
                    round(start.x + (x - start.x) * share),
                    round(start.y + (y - start.y) * share),
                )
            self.sleep(duration / steps)
        self._report(x, y)
        self.sleep(self.module.PAUSE)

    def record(self, start, action) -> np.ndarray:
        """Run ``action`` with the pointer at ``start`` and return what it did."""
        self.now = 0.0
        self.position = _Pair(round(start[0]), round(start[1]))
        self.reports = [(0.0, *self.position)]
        action()
        return np.array(self.reports, float)

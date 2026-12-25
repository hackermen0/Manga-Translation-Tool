"""Lets the user end the wait for Gemini, from another thread than the one that is waiting."""

import asyncio
import time
from typing import Any, Awaitable, Callable

LOOK_UP_SECONDS = 0.2  # how often a wait looks at what the user wants


class Stopped(Exception):
    """The user no longer wants this translation."""


class FullPriceWanted(Exception):
    """The user would rather pay the full price than wait."""


class Patience:
    def __init__(self) -> None:
        self.half_price = False  # whether a half-price answer is being waited for
        self._wish: type[Exception] | None = None

    def stop(self) -> None:
        self._wish = Stopped

    def use_full_price(self) -> None:
        if self.half_price and self._wish is None:
            self.half_price = False
            self._wish = FullPriceWanted

    async def wait(self, work: Callable[[], Awaitable[Any]], seconds: float) -> Any:
        """
        Do the work and return its result. If it takes longer than this, or the user has had
        enough, the work is cancelled (which hangs up on Google) and that is raised.
        """
        self._look_up()
        task = asyncio.ensure_future(work())
        end = time.monotonic() + seconds
        try:
            while not (await asyncio.wait({task}, timeout=LOOK_UP_SECONDS))[0]:
                self._look_up()
                if time.monotonic() > end:
                    raise TimeoutError("The request timed out")
            return task.result()
        finally:
            if not task.done():
                task.cancel()
                await asyncio.wait({task}, timeout=5)

    def _look_up(self) -> None:
        wish, self._wish = self._wish, None
        if wish:
            raise wish()

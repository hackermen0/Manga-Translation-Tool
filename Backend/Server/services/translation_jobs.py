"""Runs translations in the background, so a slow or lost connection never means paying twice."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from typing import Callable

from translation.patience import Patience, Stopped

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="translate")
_jobs: dict[tuple[str, str], "Job"] = {}
_lock = threading.Lock()

WAIT_SECONDS = 25  # well below the time after which browsers drop a request


class Job:
    def __init__(self, work: Callable[[Patience], dict]):
        self.patience = Patience()
        self.started = time.monotonic()
        self.future = _pool.submit(work, self.patience)


def start(page: tuple[str, str], work: Callable[[Patience], dict]) -> None:
    """Start the work, unless this page is already being translated."""
    with _lock:
        job = _jobs.get(page)
        if job is None or job.future.done():
            _jobs[page] = Job(work)


def stop(page: tuple[str, str]) -> None:
    """Give up on this page. Whoever waits for it gets a status of "stopped"."""
    if job := _jobs.get(page):
        job.patience.stop()


def use_full_price(page: tuple[str, str]) -> None:
    """Stop waiting for a half-price answer and ask at full price instead."""
    if job := _jobs.get(page):
        job.patience.use_full_price()


def wait(page: tuple[str, str]) -> dict | None:
    """The result, or None if there is no such job. Raises the error if the work failed."""
    job = _jobs.get(page)
    if job is None:
        return None
    try:
        result = job.future.result(timeout=WAIT_SECONDS)
    except Stopped:
        result = {"status": "stopped"}
    except TimeoutError:
        if not job.future.done():
            return {
                "status": "working",
                "seconds": round(time.monotonic() - job.started),
                "half_price": job.patience.half_price,
            }
        raise
    finally:
        if job.future.done():
            with _lock:
                if _jobs.get(page) is job:
                    del _jobs[page]
    return result

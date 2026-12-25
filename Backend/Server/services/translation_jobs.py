"""Runs translations in the background, so a slow or lost connection never means paying twice."""

import threading
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from typing import Callable

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="translate")
_jobs: dict[tuple[str, str], Future] = {}
_lock = threading.Lock()

WAIT_SECONDS = 25  # well below the time after which browsers drop a request


def start(page: tuple[str, str], work: Callable[[], dict]) -> None:
    """Start the work, unless this page is already being translated."""
    with _lock:
        job = _jobs.get(page)
        if job is None or job.done():
            _jobs[page] = _pool.submit(work)


def wait(page: tuple[str, str]) -> dict | None:
    """The result, or None if there is no such job. Raises the error if the work failed."""
    job = _jobs.get(page)
    if job is None:
        return None
    try:
        result = job.result(timeout=WAIT_SECONDS)
    except TimeoutError:
        if not job.done():
            return {"status": "working"}
        raise
    finally:
        if job.done():
            with _lock:
                if _jobs.get(page) is job:
                    del _jobs[page]
    return result

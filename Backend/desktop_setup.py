"""Fetch every model the installed app needs, reporting progress as lines of JSON.

    {"step": "models", "done": 12.5, "total": 341.9}      in megabytes

The app runs this once, after installing the Python packages. Whatever is already
on disk is kept, so running it again goes on after a lost connection.
"""

import json
import threading
from pathlib import Path

import download_models

SIZES = {  # megabytes, for the progress bar
    "speech_bubble_detector.pt": 54.9,
    "text_detector.onnx": 80.7,
    "lama_manga_dynamic.onnx": 206.3,
}
READER = "kha-white/manga-ocr-base"
READER_SIZE = 444.2


def report(step: str, done: float, total: float) -> None:
    print(json.dumps({"step": step, "done": round(min(done, total), 1), "total": total}), flush=True)


def fetch_models() -> None:
    total, done = round(sum(SIZES.values()), 1), 0.0
    for name, size in SIZES.items():
        report("models", done, total)
        if not download_models.is_valid(name):
            before = done
            download_models.download(name, lambda n: report("models", before + n / 1e6, total))
        done += size
    report("models", total, total)


def fetch_reader() -> None:
    """The Japanese text reader. Loading it once also proves that the packages work."""
    from huggingface_hub import constants

    folder, finished = Path(constants.HF_HUB_CACHE), threading.Event()

    def watch() -> None:
        while not finished.wait(0.5):
            files = [f for f in folder.glob("models--kha-white--manga-ocr-base/blobs/*")]
            report("reader", sum(f.stat().st_size for f in files if f.exists()) / 1e6, READER_SIZE)

    threading.Thread(target=watch, daemon=True).start()
    try:
        from manga_ocr import MangaOcr

        MangaOcr(READER)
    finally:
        finished.set()
    report("reader", READER_SIZE, READER_SIZE)


if __name__ == "__main__":
    fetch_models()
    fetch_reader()

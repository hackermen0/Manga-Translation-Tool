"""Fetch every model the installed app needs, reporting progress as lines of JSON.

    {"step": "models", "done": 12.5, "total": 626.4}      in megabytes

The app runs this once, after installing the Python packages. Whatever is already
on disk is kept, so running it again goes on after a lost connection.
"""

import json

import download_models

SIZES = {  # megabytes, for the progress bar
    "speech_bubble_detector.onnx": 109.0,
    "text_detector.onnx": 80.7,
    "lama_manga_dynamic.onnx": 206.3,
    "manga_ocr_encoder.onnx": 176.5,
    "manga_ocr_decoder.onnx": 54.0,
    "manga_ocr_vocab.txt": 0.1,
}


def report(done: float, total: float) -> None:
    done = round(min(done, total), 1)
    print(json.dumps({"step": "models", "done": done, "total": total}), flush=True)


def fetch_models() -> None:
    total, done = round(sum(SIZES.values()), 1), 0.0
    for name, size in SIZES.items():
        report(done, total)
        if not download_models.is_valid(name):
            before = done
            download_models.download(name, lambda n: report(before + n / 1e6, total))
        done += size
    report(total, total)


if __name__ == "__main__":
    fetch_models()

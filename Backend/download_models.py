"""Download the model weights used by the backend into Backend/models/.

    python Backend/download_models.py            # fetch whatever is missing
    python Backend/download_models.py --check    # verify the files on disk

Uses only the standard library. Every file is verified against a pinned SHA-256
before it is moved into place, so an interrupted download never leaves a
half-written model behind.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import urllib.request
from collections.abc import Callable
from pathlib import Path

MODELS_DIR = Path(os.environ.get("BUBBLEWRIGHT_DATA_DIR") or Path(__file__).parent).resolve() / "models"
# All links name an exact version, so they keep working if a file changes or moves.
REPOSITORY_URL = (
    "https://raw.githubusercontent.com/hackermen0/Bubblewright/"
    "d65395422fa338839982d1d6eefc406f886ce3fe/Backend/models"
)
BUBBLES_URL = (
    "https://huggingface.co/bubblewright/manga-speech-bubble-segmentation/resolve/"
    "61bfef4a0c3cc438793dcfcaeaa5297ccc851ff8"
)
LETTERS_URL = (
    "https://huggingface.co/bubblewright/manga-letter-segmentation/resolve/"
    "c1290413bc22c4d934c05f04410e9d73a1b2841b"
)
READER_URL = (
    "https://huggingface.co/bubblewright/manga-ocr-onnx/resolve/"
    "5f4c82c8cca9abed01f415c0f7638371c93e29d2"
)

MODELS = {
    # YOLOv8m-seg fine-tuned for this project; made with huggingface/build.py.
    "speech_bubble_detector.onnx": {
        "url": f"{BUBBLES_URL}/manga-speech-bubble-segmentation.onnx",
        "sha256": "d1a12131690595b623478b783d7cfc9e3b3bf4269568aed4afe32e748cccd636",
        "size": 108983246,
    },
    # YOLO12m from deepghs/AnimeText_yolo (GPL-3.0), mirrored because the
    # original repository requires a Hugging Face login.
    "text_detector.onnx": {
        "url": f"{REPOSITORY_URL}/text_detector.onnx",
        "sha256": "c1ab3098b067ffa0368d9a52520e5e5b20faacd25a780aa9405e743f788b29db",
        "size": 80709725,
    },
    # Trained for this project with Backend/letter_segmentation.
    "letter_segmentation.onnx": {
        "url": f"{LETTERS_URL}/manga-letter-segmentation.onnx",
        "sha256": "70e6e4f4236aea0578bcdb58c41891dfb7dbbc28844f38157e6b5a73bf7d192e",
        "size": 20232788,
    },
    # LaMa fine-tuned on manga, dynamic input size (Apache-2.0).
    "lama_manga_dynamic.onnx": {
        "url": "https://huggingface.co/ogkalu/lama-manga-onnx-dynamic/resolve/"
        "ee4ed4a8447b6730fc41d34f90876b6c48af925a/lama-manga-dynamic.onnx",
        "sha256": "de31ffa5ba26916b8ea35319f6c12151ff9654d4261bccf0583a69bb095315f9",
        "size": 206291843,
    },
    # MangaOCR by kha-white (Apache-2.0); converted with huggingface/build_reader.py.
    "manga_ocr_encoder.onnx": {
        "url": f"{READER_URL}/manga_ocr_encoder.onnx",
        "sha256": "509104d3c94580421c9f314edc5b3cfac6cf5d12be702ec29d70450927d21d61",
        "size": 176453075,
    },
    "manga_ocr_decoder.onnx": {
        "url": f"{READER_URL}/manga_ocr_decoder.onnx",
        "sha256": "3bfd226a3d1fc1ac01d6f7ce9ea230b38c3dad7c198982f4118b64fb373fcbf3",
        "size": 53982535,
    },
    "manga_ocr_vocab.txt": {
        "url": f"{READER_URL}/manga_ocr_vocab.txt",
        "sha256": "344fbb6b8bf18c57839e924e2c9365434697e0227fac00b88bb4899b78aa594d",
        "size": 24072,
    },
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def is_present(name: str) -> bool:
    """Whether a finished download is there. Quick, as it only compares the size."""
    path = MODELS_DIR / name
    return path.exists() and path.stat().st_size == MODELS[name]["size"]


def is_valid(name: str) -> bool:
    path = MODELS_DIR / name
    return path.exists() and sha256_of(path) == MODELS[name]["sha256"]


def download(name: str, on_progress: Callable[[int], None] = lambda done: None) -> Path:
    """Download one model, verify its checksum and move it into place."""
    model = MODELS[name]
    target = MODELS_DIR / name
    partial = target.with_suffix(target.suffix + ".part")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Downloading {name} ...")
    try:
        with urllib.request.urlopen(model["url"], timeout=60) as response:
            with open(partial, "wb") as f:
                while chunk := response.read(1 << 20):
                    f.write(chunk)
                    on_progress(f.tell())
        if sha256_of(partial) != model["sha256"]:
            raise ValueError(f"Checksum mismatch for {name}")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)

    print(f"Saved {target}")
    return target


def percentage(name: str) -> Callable[[int], None]:
    """Shows the progress of a file on one line of the terminal, which it keeps rewriting."""
    total, shown = MODELS[name]["size"], -1

    def show(done: int) -> None:
        nonlocal shown
        percent = min(done * 100 // total, 100)
        if percent != shown and total > 1e6 and sys.stdout.isatty():
            shown = percent
            line = f"  {percent:3d}%  {done / 1e6:.0f} of {total / 1e6:.0f} MB"
            print(f"\r{line:<30}", end="\n" if percent == 100 else "", flush=True)

    return show


def main() -> int:
    parser = argparse.ArgumentParser(description="Download the backend model weights.")
    parser.add_argument(
        "--check", action="store_true", help="Only verify the files already on disk."
    )
    args = parser.parse_args()

    failed = False
    for name in MODELS:
        if is_valid(name):
            print(f"OK       {name}")
        elif args.check:
            print(f"MISSING  {name}")
            failed = True
        else:
            try:
                download(name, percentage(name))
            except (OSError, ValueError) as error:
                print(f"\nFAILED   {name}: {error}", file=sys.stderr)
                failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

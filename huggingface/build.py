"""Build the Hugging Face upload of the speech bubble model.

    python huggingface/build.py OUTPUT_FOLDER

Copies the model without the folder names from the computer that trained it,
adds an ONNX version, and puts the model page beside them.
"""

import shutil
import sys
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Backend" / "models" / "speech_bubble_detector.pt"
PAGE = Path(__file__).with_name("manga-speech-bubble-segmentation")
NAME = "manga-speech-bubble-segmentation"
PATHS = {"model": "yolov8m-seg.pt", "data": "manga.yaml", "project": None, "save_dir": None}


def clean(source: Path, target: Path) -> None:
    # Only for our own file: loading a .pt this way can run code inside it.
    saved = torch.load(source, map_location="cpu", weights_only=False)
    for record in (saved["train_args"], saved["model"].args):
        record.update({key: value for key, value in PATHS.items() if key in record})
    saved.pop("git", None)
    torch.save(saved, target)


def main() -> None:
    output = Path(sys.argv[1])
    shutil.copytree(PAGE, output, dirs_exist_ok=True)
    weights = output / f"{NAME}.pt"
    clean(SOURCE, weights)
    YOLO(weights).export(format="onnx", imgsz=1024, dynamic=True, simplify=False, device="cpu")
    for file in (weights, weights.with_suffix(".onnx")):
        data = file.read_bytes()
        for trace in (b"/kaggle/", b"gamingartist", b"Users\\", b"/home/"):
            if trace in data:
                raise SystemExit(f"{file.name} still contains {trace.decode()}")
        print(f"{file.name}: {len(data) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()

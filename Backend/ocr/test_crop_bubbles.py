#!/usr/bin/env python3
"""
Runs MangaOCR over the bubbles listed in a *_bubble_metadata.json file.

    python Backend/ocr/test_crop_bubbles.py --image page.jpg --metadata page_bubble_metadata.json
"""

import argparse
import json
from pathlib import Path

from ocr.processor import MangaOCRProcessor
from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument(
        "--output", type=Path, help="Defaults to <metadata>_ocr.json next to the input."
    )
    args = parser.parse_args()
    output = args.output or args.metadata.with_name(f"{args.metadata.stem}_ocr.json")

    bubbles = json.loads(args.metadata.read_text(encoding="utf-8"))
    page = Image.open(args.image)
    ocr = MangaOCRProcessor().read

    for bubble in bubbles:
        box = bubble["bbox"]
        crop = page.crop((box["x1"], box["y1"], box["x2"], box["y2"]))
        bubble["original_text"] = ocr(crop)
        print(bubble["bubble_id"], bubble["original_text"])

    output.write_text(json.dumps(bubbles, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {output}")


if __name__ == "__main__":
    main()

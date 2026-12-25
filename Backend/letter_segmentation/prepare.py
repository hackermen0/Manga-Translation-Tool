"""Turn the Manga109 Segmentation labels into small per-page files for training.

    python -m letter_segmentation.prepare --labels annotations --images images --output index

Only pages whose image is present are kept, so with Manga109-s the labels of the
other books are dropped. The published split is kept: no book is in two splits.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from PIL import Image

LETTERING = {1: "text", 2: "sfx"}
GOLD = "gold_zenodo_refined"  # painted by hand; the other masks were made by models


def check_size(path: Path, image: dict) -> None:
    """The masks were drawn on the 2026 pages; on any others they would be out of place."""
    with Image.open(path) as page:
        size, expected = page.size, (image["width"], image["height"])
    if size != expected:
        raise SystemExit(
            f"{image['file_name']} is {size[0]} x {size[1]} px, but its masks are for "
            f"{expected[0]} x {expected[1]}. Use the Manga109-s release of 21 May 2026."
        )


def convert(coco: dict, images: Path) -> list[dict]:
    """One record per page: its file, and each piece of lettering on it."""
    pages = {}
    for image in coco["images"]:
        if (images / image["file_name"]).exists():
            check_size(images / image["file_name"], image)
            pages[image["id"]] = {"file": image["file_name"], "book": image["book"], "letters": []}
    for item in coco["annotations"]:
        page, kind = pages.get(item["image_id"]), LETTERING.get(item["category_id"])
        attributes = item["attributes"]
        if page is None or kind is None:
            continue
        page["letters"].append(
            {
                "kind": kind,
                "box": [round(value) for value in item["bbox"]],
                "outline": attributes.get("human_polygon"),
                # Boxed but not masked, so its pixels must not count as background.
                "mask": item["segmentation"] if attributes.get("has_mask", True) else None,
                "gold": attributes.get("quality_tier") == GOLD,
            }
        )
    return list(pages.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--labels", type=Path, required=True, help="folder of *.coco.json")
    parser.add_argument("--images", type=Path, required=True, help="Manga109-s images folder")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    for split in ("train", "validation", "test"):
        with (args.labels / f"{split}.coco.json").open(encoding="utf-8") as file:
            pages = convert(json.load(file), args.images)
        if not pages:
            raise SystemExit(f"No pages of the {split} books were found in {args.images}")
        with (args.output / f"{split}.jsonl").open("w", encoding="utf-8") as file:
            file.writelines(json.dumps(page) + "\n" for page in pages)
        counts = Counter(
            (item["kind"], "by hand" if item["gold"] else "by model")
            for page in pages
            for item in page["letters"]
        )
        books = len({page["book"] for page in pages})
        print(f"{split}: {books} books, {len(pages)} pages, {dict(counts)}")


if __name__ == "__main__":
    main()

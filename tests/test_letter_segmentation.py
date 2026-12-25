import numpy as np
import pytest
from PIL import Image

from letter_segmentation.prepare import convert


def label(number, category=1, image=1, **attributes):
    return {
        "image_id": image,
        "category_id": category,
        "bbox": [100.4, 100, 60, 80],
        "segmentation": {"size": [600, 700], "counts": f"mask {number}"},
        "attributes": attributes,
    }


def test_only_lettering_on_pages_at_hand_is_kept(tmp_path):
    (tmp_path / "Here").mkdir()
    Image.new("L", (700, 600)).save(tmp_path / "Here" / "001.jpg")
    coco = {
        "images": [
            {"id": 1, "file_name": "Here/001.jpg", "book": "Here", "width": 700, "height": 600},
            {"id": 2, "file_name": "Missing/001.jpg", "book": "Missing"},
        ],
        "annotations": [
            label(0, quality_tier="gold_zenodo_refined"),
            label(1, category=2, has_mask=False),
            label(2, category=3),  # a bubble
            label(3, image=2),
        ],
    }
    (page,) = convert(coco, tmp_path)
    text, sfx = page["letters"]
    assert (text["kind"], text["gold"], text["box"]) == ("text", True, [100, 100, 60, 80])
    assert (sfx["kind"], sfx["gold"], sfx["mask"]) == ("sfx", False, None)


def test_pages_of_another_size_are_refused(tmp_path):
    Image.new("L", (350, 300)).save(tmp_path / "001.jpg")
    page = {"id": 1, "file_name": "001.jpg", "book": "Here", "width": 700, "height": 600}
    with pytest.raises(SystemExit, match="21 May 2026"):
        convert({"images": [page], "annotations": []}, tmp_path)


def test_masks_checked_by_a_person_are_told_apart(tmp_path):
    Image.new("L", (700, 600)).save(tmp_path / "001.jpg")
    page = {"id": 1, "file_name": "001.jpg", "book": "Here", "width": 700, "height": 600}
    labels = [
        label(0, category=2, mask_review="sfx convention: trim, strokes reviewed"),
        label(1, category=2, mask_review="sfx convention: trim (settled)"),
        label(2, svg_id="text1"),
        label(3) | {"iscrowd": 1},  # unsure, so neither letters nor background
    ]
    (record,) = convert({"images": [page], "annotations": labels}, tmp_path)
    assert [item["gold"] for item in record["letters"]] == [True, False, True, False]
    assert [item["mask"] is None for item in record["letters"]] == [False, False, False, True]


def test_larger_comics_are_shrunk_to_the_size_of_manga_pages(tmp_path):
    pytest.importorskip("torch")
    rle = pytest.importorskip("pycocotools.mask")
    from letter_segmentation.data import LetterCrops

    Image.new("RGB", (1700, 2340), "white").save(tmp_path / "001.png")
    mask = np.zeros((2340, 1700), np.uint8, order="F")
    mask[1000:1200, 800:900] = 1
    page = {"id": 1, "file_name": "001.png", "kind": "western", "width": 1700, "height": 2340}
    item = label(0) | {"bbox": [800, 1000, 100, 200], "segmentation": rle.encode(mask)}
    (record,) = convert({"images": [page], "annotations": [item]}, tmp_path, extra=True)
    planes, target = LetterCrops([record], "elsewhere", augment=False)[0]
    ys, xs = np.nonzero(target == 1)
    assert planes.shape == (4, 512, 512)
    assert (np.ptp(xs) + 1, np.ptp(ys) + 1) == (50, 100)
    assert planes[3][ys, xs].all()  # the region still lies over the letters


def test_crops_ask_only_for_the_lettering_in_their_region(tmp_path):
    pytest.importorskip("torch")
    rle = pytest.importorskip("pycocotools.mask")
    import cv2

    from letter_segmentation.data import IGNORE, LetterCrops

    cv2.imwrite(str(tmp_path / "page.png"), np.full((600, 700, 3), 200, np.uint8))

    def letters(x, y, masked=True):
        mask = np.zeros((600, 700), np.uint8, order="F")
        mask[y + 20 : y + 60, x + 20 : x + 40] = 1
        return {
            "kind": "text",
            "box": [x, y, 60, 80],
            "outline": None,
            "mask": rle.encode(mask) if masked else None,
            "gold": False,
        }

    page = {
        "file": "page.png",
        "book": "Book",
        "letters": [letters(100, 100), letters(300, 100), letters(100, 185, masked=False)],
    }
    crops = LetterCrops([page], tmp_path, augment=False)
    assert len(crops) == 2  # lettering without a mask is not asked for
    planes, target = crops[0]
    assert planes.shape == (4, 512, 512) and target.shape == (512, 512)
    assert (target[120:160, 120:140] == 1).all() and (target == 1).sum() == 800
    assert (target[186:195, 110:150] == IGNORE).all()  # nor held against the model
    varied = LetterCrops([page], tmp_path, augment=True)
    assert set(np.unique(varied[0][1])) <= {0, 1, IGNORE}

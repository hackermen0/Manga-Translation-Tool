import cv2
import numpy as np

from services.bubble_finder import find_bubbles

PAGE = (200, 300)


def region(left, top, right, bottom):
    mask = np.zeros(PAGE, np.uint8)
    mask[top:bottom, left:right] = 255
    return mask


def find(tmp_path, stub_model, *masks, letters_at=None):
    """Which of the detector's regions are kept, by their number."""
    path = tmp_path / "page.png"
    cv2.imwrite(str(path), np.full((*PAGE, 3), 255, np.uint8))

    class Detector:
        def process_page(self, image_path, conf):
            return {"bubbles": [{"bubble_id": i + 1, "mask": m} for i, m in enumerate(masks)]}

    stub_model("get_bubble_detector", Detector())
    if letters_at is not None:
        letters = region(*letters_at) > 0
        stub_model("get_letter_finder", lambda image, mask: letters)
    kept = find_bubbles(str(path))
    assert [b["bubble_id"] for b in kept] == list(range(1, len(kept) + 1))
    return [i + 1 for b in kept for i, m in enumerate(masks) if m is b["mask"]]


def test_regions_without_lettering_are_not_bubbles(tmp_path, stub_model):
    empty, dots = region(0, 0, 50, 40), region(100, 50, 180, 150)
    assert find(tmp_path, stub_model, empty, dots, letters_at=(130, 90, 134, 110)) == [2]
    # Lettering beside a region doesn't count.
    assert find(tmp_path, stub_model, empty, letters_at=(50, 0, 60, 40)) == []


def test_every_region_is_kept_without_the_letter_model(tmp_path, stub_model):
    assert find(tmp_path, stub_model, region(0, 0, 50, 40)) == [1]


def test_two_bubbles_found_again_as_one_are_kept_as_two(tmp_path, stub_model):
    joined, top, bottom = region(20, 20, 120, 180), region(20, 20, 120, 80), region(20, 78, 120, 180)
    assert find(tmp_path, stub_model, joined, top, bottom) == [2, 3]


def test_other_overlaps_are_left_to_the_user(tmp_path, stub_model):
    whole, half, inside = region(20, 20, 120, 180), region(20, 20, 120, 100), region(40, 40, 80, 80)
    assert find(tmp_path, stub_model, whole, half) == [1, 2]
    # A small bubble inside a part doesn't make up the rest of the region.
    assert find(tmp_path, stub_model, whole, half, inside) == [1, 2, 3]
    # Two that share most of their area aren't separate parts.
    shifted = region(20, 40, 120, 180)
    assert find(tmp_path, stub_model, whole, region(20, 20, 120, 160), shifted) == [1, 2, 3]

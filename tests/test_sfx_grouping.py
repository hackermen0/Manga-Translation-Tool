"""Text found by the detector is split into bubble dialogue and sound effects."""

import cv2
import numpy as np
import pytest

from sfx_detection.masker import extract_sfx_mask_and_contours, generate_single_sfx_mask


@pytest.fixture
def page():
    image = np.full((300, 400, 3), 255, np.uint8)
    cv2.putText(image, "HI", (50, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 4)
    cv2.putText(image, "BAM", (230, 220), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 4)
    return image


DIALOGUE_BOX = [45, 80, 115, 125]
SFX_BOX = [225, 180, 350, 225]


def bubble_mask(page):
    mask = np.zeros(page.shape[:2], np.uint8)
    cv2.ellipse(mask, (80, 100), (70, 60), 0, 0, 360, 255, -1)
    return mask


def test_text_inside_a_bubble_is_not_a_sound_effect(page):
    result = extract_sfx_mask_and_contours(page, [bubble_mask(page)], [DIALOGUE_BOX, SFX_BOX])
    assert [r["bbox"] for r in result["sfx_regions"]] == [SFX_BOX]
    assert result["master_mask"][:, :200].max() == 0


def test_mask_covers_the_lettering_but_not_the_whole_box(page):
    result = extract_sfx_mask_and_contours(page, [], [SFX_BOX])
    x1, y1, x2, y2 = SFX_BOX
    ink = page[y1:y2, x1:x2, 0] < 128
    mask = result["master_mask"][y1:y2, x1:x2] > 0
    assert mask[ink].mean() > 0.95
    assert mask.mean() < 0.9


def test_boxes_are_clamped_and_empty_boxes_skipped(page):
    boxes = [[-50, -50, 30, 30], [100, 100, 100, 150]]
    result = extract_sfx_mask_and_contours(page, [], boxes)
    assert [r["bbox"] for r in result["sfx_regions"]] == [[0, 0, 30, 30]]


def test_blank_region_falls_back_to_the_polygon():
    blank = np.full((100, 100, 3), 255, np.uint8)
    square = [{"x": x, "y": y} for x, y in [(20, 20), (60, 20), (60, 60), (20, 60)]]
    mask = generate_single_sfx_mask(blank, square, dilation_kernel_size=0)
    assert mask[40, 40] == 255
    assert mask[5, 5] == 0

import cv2
import numpy as np
import pytest

import dependencies
from inpainting.letter_model import LetterFinder
from inpainting.text_mask import letter_mask
from sfx_style.measure import measure


class FakeSession:
    """Says that whatever is dark on the crop is lettering."""

    def run(self, _, inputs):
        self.planes = inputs["planes"]
        assert self.planes.shape[1] == 4 and self.planes.max() <= 1
        assert all(side % 32 == 0 and side >= 512 for side in self.planes.shape[2:])
        return [5.0 - 10 * self.planes[:, :1]]


def box(shape, x1, y1, x2, y2):
    mask = np.zeros(shape[:2], np.uint8)
    mask[y1:y2, x1:x2] = 255
    return mask


@pytest.mark.parametrize("size", [(1170, 830), (2340, 1660), (600, 420), (300, 200)])
@pytest.mark.parametrize("corner", [(0, 0), (0.4, 0.4), (0.8, 0.8)])
def test_letters_are_found_where_they_are_on_any_page_size(size, corner):
    page = np.full((*size, 3), 255, np.uint8)
    y, x = (int(share * side) for share, side in zip(corner, size))
    page[y + 10 : y + 30, x + 10 : x + 22] = 0
    session = FakeSession()
    found = LetterFinder(session)(page, box(size, x, y, x + 40, y + 40))
    dark = page[..., 0] == 0
    assert found.shape == size and session.planes[0, 3].any()
    assert (found & dark).sum() / (found | dark).sum() > 0.85


def test_a_region_as_large_as_the_page_is_read_whole():
    page = np.full((2000, 1400, 3), 255, np.uint8)
    page[1900:1950, 1300:1350] = 0
    found = LetterFinder(FakeSession())(page, box(page.shape, 0, 0, 1400, 2000))
    assert found[1925, 1325] and not found[:1800].any()


def finds(*boxes):
    def find(image, region):
        found = np.zeros(region.shape, bool)
        for x1, y1, x2, y2 in boxes:
            found[y1:y2, x1:x2] = True
        return found

    return find


def page_with_stroke():
    """A stroke from y=100 to 180 on grey artwork."""
    page = np.full((300, 300, 3), 150, np.uint8)
    page[100:180, 100:112] = 0
    return page, box(page.shape, 80, 80, 200, 200)


def test_letters_of_the_neighbour_are_left_alone():
    page, region = page_with_stroke()
    mask = letter_mask(page, region, find=finds((100, 100, 112, 180), (203, 100, 225, 180)))
    assert mask[140, 105] and not mask[:, 190:].any()


@pytest.mark.parametrize("until, whole", [(160, True), (120, False)])
def test_only_letters_found_for_the_most_part_are_completed(until, whole):
    page, region = page_with_stroke()
    mask = letter_mask(page, region, find=finds((100, 100, 112, until)))
    assert mask[110, 105] and bool(mask[175, 105]) == whole


def test_rules_decide_where_the_model_finds_nothing():
    page, region = page_with_stroke()
    by_rules = letter_mask(page, region)
    assert by_rules[140, 105]
    assert (letter_mask(page, region, find=finds()) == by_rules).all()


def test_bare_paper_around_letters_is_no_outline():
    page = np.full((300, 300, 3), 255, np.uint8)
    page[100:180, 100:112] = 0
    region = box(page.shape, 60, 60, 160, 220)
    find = finds((100, 100, 112, 180))
    # Ever more grey further out, as where a letter stands between bits of art.
    for step in range(12):
        page[100:180, 116 + step] = 0 if step % 2 else 255
    assert not letter_mask(page, region, find=find)[140, 120]
    # A white band that ends at once is one, and goes too.
    page[:] = 90
    page[93:187, 93:119] = 255
    page[100:180, 100:112] = 0
    assert letter_mask(page, region, find=find)[140, 94]


def test_sound_effects_are_measured_from_the_letters_found():
    page = np.full((300, 300, 3), 255, np.uint8)
    page[60:140, 60:72] = 0
    page[60:240, 150:200] = 0  # hair, much larger than the letter
    region = box(page.shape, 40, 40, 220, 250)
    style = measure(page, region, finds((60, 60, 72, 140)))
    assert style["confident"] and abs(style["stroke"] - 12) < 2
    assert all(abs(point["x"] - 66) < 4 for point in style["spine"])


def test_the_model_is_optional(monkeypatch):
    present = []
    monkeypatch.setattr(dependencies, "is_present", lambda name: name in present)
    monkeypatch.setattr(dependencies, "_open_letter_finder", lambda: "finder")
    assert dependencies.get_letter_finder() is None
    present.append(dependencies.LETTER_FINDER_WEIGHTS.name)  # downloaded while the server runs
    assert dependencies.get_letter_finder() == "finder"

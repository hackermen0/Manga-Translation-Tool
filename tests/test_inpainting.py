import cv2
import numpy as np
import pytest

from inpainting.lama import redraw
from inpainting.processors.programmatic import ProgrammaticProcessor
from services.page_eraser import Region, erase_page, polygon_region

BOX = {"x1": 10, "y1": 10, "x2": 90, "y2": 90}


def round_mask():
    mask = np.zeros((100, 100), np.uint8)
    cv2.ellipse(mask, (50, 50), (39, 39), 0, 0, 360, 255, -1)
    return mask


def test_flat_bubble_is_filled_with_its_own_background_colour():
    page = np.full((100, 100, 3), 200, np.uint8)
    page[45:55, 45:55] = 0
    patch = ProgrammaticProcessor(use_median_color=True).clean_solid_bubble(
        page, round_mask(), BOX
    )
    assert (patch == 200).all()


def test_textured_bubble_is_left_for_another_engine():
    noise = np.random.default_rng(0).integers(0, 255, (100, 100, 3), dtype=np.uint8)
    assert ProgrammaticProcessor().clean_solid_bubble(noise, round_mask(), BOX) is None


class Node:
    def __init__(self, name, channels):
        self.name, self.shape = name, ["batch", channels, "h", "w"]


class FakeLama:
    """Paints everything mid-grey; optionally only accepts 512x512 like some exports."""

    def __init__(self, fixed_size=False, error=None):
        self.fixed_size, self.error, self.shapes, self.masks = fixed_size, error, [], []

    def get_inputs(self):
        return [Node("image", 3), Node("mask", 1)]

    def run(self, _, inputs):
        shape = inputs["image"].shape
        self.shapes.append(shape)
        self.masks.append(inputs["mask"][0, 0] > 0)
        assert inputs["mask"].shape == (1, 1, *shape[2:])
        if self.error:
            raise self.error
        if self.fixed_size and shape[2:] != (512, 512):
            raise RuntimeError("Got invalid dimensions for input: image")
        return [np.full(shape, 0.5, np.float32)]


def no_model():
    raise AssertionError("the model is not needed here")


def region(x1, y1, x2, y2, is_sfx=True):
    return polygon_region([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], (300, 300), is_sfx)


def draw_letter(page, x=100, y=100, thickness=8, color=(0, 0, 0)):
    """A katakana-like shape in a 100 px box; returns the pixels it changed."""
    before = page.copy()
    for start, end in [((20, 25), (80, 25)), ((22, 52), (76, 52)), ((52, 25), (38, 82))]:
        cv2.line(
            page,
            (x + start[0], y + start[1]),
            (x + end[0], y + end[1]),
            color,
            thickness,
            cv2.LINE_AA,
        )
    return (page != before).any(axis=2)


def gradient_page():
    ramp = np.linspace(120, 220, 300).astype(np.uint8)
    return np.dstack([np.tile(ramp, (300, 1))] * 3)


def dotted_page():
    page = np.full((300, 300, 3), 255, np.uint8)
    for row, y in enumerate(range(2, 300, 5)):
        for x in range(2 + 2 * (row % 2), 300, 5):
            cv2.circle(page, (x, y), 1, (60, 60, 60), -1)
    return page


def test_lama_receives_a_multiple_of_eight_and_only_the_mask_changes():
    patch = np.random.default_rng(0).integers(0, 255, (101, 93, 3), dtype=np.uint8)
    mask = np.zeros((101, 93), np.uint8)
    mask[40:60, 40:60] = 255
    session = FakeLama()
    result = redraw(session, patch, mask)
    assert session.shapes == [(1, 3, 104, 96)]
    assert (result[mask == 0] == patch[mask == 0]).all()
    assert (np.abs(result[mask > 0].astype(int) - 128) <= 1).all()


def test_lama_falls_back_to_fixed_size():
    session = FakeLama(fixed_size=True)
    patch, mask = np.zeros((64, 64, 3), np.uint8), np.full((64, 64), 255, np.uint8)
    assert redraw(session, patch, mask).shape == patch.shape
    assert session.shapes[-1] == (1, 3, 512, 512)


def test_other_lama_errors_are_not_swallowed():
    patch, mask = np.zeros((64, 64, 3), np.uint8), np.full((64, 64), 255, np.uint8)
    with pytest.raises(RuntimeError, match="out of memory"):
        redraw(FakeLama(error=RuntimeError("out of memory")), patch, mask)


@pytest.mark.parametrize("thickness", [3, 6, 14])
def test_lettering_on_plain_paper_takes_the_paper_colour(thickness):
    page = np.full((300, 300, 3), 230, np.uint8)
    draw_letter(page, thickness=thickness)
    result = erase_page(page, [region(105, 105, 195, 195)], no_model)
    assert (result == 230).all()


def test_lettering_on_a_gradient_is_blended_without_the_model():
    clean = gradient_page()
    page = clean.copy()
    draw_letter(page)
    result = erase_page(page, [region(105, 105, 195, 195)], no_model)
    assert np.abs(result.astype(int) - clean).max() <= 16


def test_lettering_on_screentone_is_redrawn_and_the_tone_around_it_kept():
    clean = dotted_page()
    page = clean.copy()
    letter = draw_letter(page, thickness=10)
    session = FakeLama()
    result = erase_page(page, [region(105, 105, 195, 195)], lambda: session)
    assert session.shapes
    assert (result[letter].mean(axis=1) > 100).mean() > 0.98  # no ink left
    far = cv2.dilate(letter.astype(np.uint8), np.ones((21, 21), np.uint8)) == 0
    assert (result[far] == clean[far]).all()


@pytest.mark.parametrize("edge", ["outlined", "white"])
def test_letters_with_an_edge_are_erased_whole(edge):
    page = dotted_page()
    outer, inner = ((255,) * 3, (0,) * 3) if edge == "outlined" else ((0,) * 3, (255,) * 3)
    letter = draw_letter(page, thickness=17, color=outer)
    draw_letter(page, thickness=9, color=inner)
    result = erase_page(page, [region(100, 100, 200, 200)], FakeLama)
    assert (np.abs(result[letter].astype(int) - 128) <= 1).all(axis=1).mean() > 0.95


def test_art_running_past_the_region_survives():
    page = np.full((300, 300, 3), 255, np.uint8)
    cv2.line(page, (0, 200), (299, 200), (0, 0, 0), 3)  # crosses the region
    cv2.line(page, (200, 0), (200, 299), (0, 0, 0), 6)  # beside it
    art = page.copy()
    draw_letter(page, thickness=9)
    result = erase_page(page, [region(105, 105, 197, 206)], FakeLama)
    assert (result[196:205, 20:180] == art[196:205, 20:180]).all()
    assert (result[:, 198:] == art[:, 198:]).all()


def test_see_through_bubble_keeps_its_background_and_outline():
    clean = dotted_page()
    outline = (150, 150), (90, 90), 0, 0, 360, (0, 0, 0), 3
    cv2.ellipse(clean, *outline)
    page = clean.copy()
    letter = draw_letter(page, thickness=9)
    mask = np.zeros((300, 300), np.uint8)
    cv2.circle(mask, (150, 150), 88, 255, -1)
    result = erase_page(page, [Region(mask, is_sfx=False)], FakeLama)
    far = cv2.dilate(letter.astype(np.uint8), np.ones((21, 21), np.uint8)) == 0
    assert (result[far] == clean[far]).all()
    assert (result[letter].mean(axis=1) > 100).mean() > 0.98


def test_only_the_chosen_kind_is_erased_and_the_other_is_hidden_from_the_model():
    page = dotted_page()
    draw_letter(page, 40, 100, thickness=10)
    other = draw_letter(page, 140, 100, thickness=10)
    regions = [region(45, 105, 135, 195), region(145, 105, 235, 195, is_sfx=False)]
    # The bubble's text is masked for the model, but stays on the page.
    session = FakeLama()
    result = erase_page(page, regions, lambda: session, bubbles=False)
    assert (result[other] == page[other]).all()
    alone = FakeLama()
    erase_page(page, regions[:1], lambda: alone)
    assert session.masks[0].sum() > alone.masks[0].sum()


def test_nothing_to_erase_returns_the_page_unchanged():
    page = dotted_page()
    assert (erase_page(page, [region(50, 50, 120, 120)], no_model) == page).all()
    assert polygon_region([(400, 400), (500, 400), (500, 500)], (300, 300), True) is None


def draw_handwriting(page):
    """Three thin letters, one below the other; returns the pixels of their strokes."""
    before = page.copy()
    for y in (90, 125, 160):
        for start, end in [((135, 0), (160, 0)), ((138, 12), (158, 12)), ((148, 0), (142, 24))]:
            cv2.line(page, (start[0], y + start[1]), (end[0], y + end[1]), (0, 0, 0), 1)
    return (page != before).any(axis=2)


def test_thin_handwriting_with_a_white_rim_is_erased_and_dark_art_beside_it_kept():
    page = np.full((300, 300, 3), 130, np.uint8)
    page[:, ::4] = page[:, 1::4] = 190  # artwork, not plain paper
    cv2.rectangle(page, (182, 120), (191, 145), (20, 20, 20), -1)
    ink = draw_handwriting(page.copy())
    page[cv2.dilate(ink.astype(np.uint8), np.ones((9, 9))) > 0] = 255
    draw_handwriting(page)
    result = erase_page(page, [region(110, 75, 205, 200)], FakeLama)
    assert result[ink].min() > 100
    assert (result[120:146, 182:192] == 20).all()


def test_thin_handwriting_over_dots_is_erased_and_the_dots_kept():
    page = dotted_page()
    ink = draw_handwriting(page)
    result = erase_page(page, [region(110, 75, 185, 200)], FakeLama)
    assert result[ink].min() > 100
    assert (result[:, :120] == page[:, :120]).all()

import cv2
import numpy as np
import pytest

from inpainting.processors.programmatic import ProgrammaticProcessor
from services.sfx_inpainting import erase_sfx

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
    """Paints everything white; optionally only accepts 512x512 like some exports."""

    def __init__(self, fixed_size=False, error=None):
        self.fixed_size, self.error, self.shapes = fixed_size, error, []

    def get_inputs(self):
        return [Node("image", 3), Node("mask", 1)]

    def run(self, _, inputs):
        shape = inputs["image"].shape
        self.shapes.append(shape)
        assert inputs["mask"].shape == (1, 1, *shape[2:])
        if self.error:
            raise self.error
        if self.fixed_size and shape[2:] != (512, 512):
            raise RuntimeError("Got invalid dimensions for input: image")
        return [np.ones(shape, np.float32)]


@pytest.fixture
def inked_page():
    page = np.full((200, 200, 3), 255, np.uint8)
    page[80:120, 95:105] = 0
    return page


REGION = [{"x": x, "y": y} for x, y in [(85, 70), (115, 70), (115, 130), (85, 130)]]


def test_lama_receives_padded_multiple_of_eight_and_erases_edges(inked_page):
    before = inked_page.copy()
    session = FakeLama()
    result = erase_sfx(inked_page, [REGION], session)
    _, _, height, width = session.shapes[0]
    assert height % 8 == 0 and width % 8 == 0
    assert result[100, 95].mean() > 200  # stroke edge replaced
    assert (result[:40] == before[:40]).all()  # outside the window untouched


def test_lama_falls_back_to_fixed_size(inked_page):
    session = FakeLama(fixed_size=True)
    erase_sfx(inked_page, [REGION], session)
    assert session.shapes[-1] == (1, 3, 512, 512)


def test_other_lama_errors_are_not_swallowed(inked_page):
    with pytest.raises(RuntimeError, match="out of memory"):
        erase_sfx(inked_page, [REGION], FakeLama(error=RuntimeError("out of memory")))

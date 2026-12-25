"""Erasing the lettering of a whole page: speech bubbles and sound effects."""

from dataclasses import dataclass
from typing import Callable

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np

from inpainting.background import fill
from inpainting.text_mask import Finder, letter_mask


@dataclass
class Region:
    """An area holding lettering, as a page-sized mask (0/255)."""

    mask: np.ndarray
    is_sfx: bool


def erase_page(
    image: np.ndarray,
    regions: list[Region],
    get_session: Callable,
    find_letters: Finder | None = None,
    bubbles: bool = True,
    sfx: bool = True,
) -> np.ndarray:
    """Return a copy of a BGR page without the lettering of the chosen kinds.

    Pixels outside the lettering are left exactly as they are. The model is
    only loaded, through `get_session`, when something needs redrawing.
    `find_letters` is the model that finds the lettering, if there is one.
    """
    letters = [
        letter_mask(image, region.mask, on_paper=not region.is_sfx, find=find_letters)
        for region in regions
    ]
    covered = np.zeros(image.shape[:2], np.uint8)
    for mask in letters:
        covered |= mask

    output = image.copy()
    for region, mask in zip(regions, letters):
        if sfx if region.is_sfx else bubbles:
            fill(image, output, mask, covered, get_session)
    return output


def polygon_region(
    points: list[tuple[float, float]], shape: tuple, is_sfx: bool, border_erosion: int = 0
) -> Region | None:
    """Rasterise a polygon drawn in the editor, or None if it lies off the page."""
    mask = np.zeros(shape[:2], np.uint8)
    if len(points) >= 3:
        cv2.fillPoly(mask, [np.array(points, dtype=np.int32)], 255)
    if border_erosion > 0 and not is_sfx:
        # Shrink the mask so the fill does not eat into the bubble outline.
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.dilate(mask, kernel, iterations=1)
        mask = cv2.erode(mask, kernel, iterations=border_erosion)
    return Region(mask, is_sfx) if mask.any() else None

"""Rebuilding what lies behind lettering, from what is around it.

The order of fills and the ring they are judged from follow Koharu
(https://github.com/koharu-rs/koharu, MIT or Apache-2.0).
"""

from typing import Callable

import cv2
import numpy as np

from .lama import redraw

RING = 4  # px read around the lettering
FEWEST = 16  # ring pixels needed to judge it
PLAIN = 16  # the most a ring of one colour strays from its median
FLAT = 10.0  # the most a ring may stray from its fit on average
LINE = 64.0  # a ring pixel this far from its fit is a line or art
TELEA_RADIUS = 5
CONTEXT = 64  # px of artwork shown to the model around the lettering


def fill(
    source: np.ndarray,
    output: np.ndarray,
    mask: np.ndarray,
    covered: np.ndarray,
    get_session: Callable,
) -> None:
    """Fill `mask` on `output`, reading the page as `source` has it.

    `covered` masks all lettering on the page, so none of it is read as
    background or copied by the model. All masks are page-sized.
    """
    box = cv2.boundingRect(mask)
    if box[2] == 0:
        return
    left = np.zeros_like(mask)
    count, labels = cv2.connectedComponents(mask[_window(box, 0, mask.shape)])
    x, y = box[:2]
    for label in range(1, count):
        shape = (labels == label).astype(np.uint8)
        px, py, pw, ph = cv2.boundingRect(shape)
        piece_box = (x + px, y + py, pw, ph)
        if not _fill_piece(source, output, shape[py : py + ph, px : px + pw], piece_box, covered):
            left[_window(piece_box, 0, mask.shape)] |= shape[py : py + ph, px : px + pw] * 255

    if left.any():
        window = _window(cv2.boundingRect(left), CONTEXT, mask.shape)
        drawn = redraw(get_session(), source[window], covered[window] | left[window])
        own = left[window] > 0
        output[window][own] = drawn[own]


def _fill_piece(source, output, shape, box, covered) -> bool:
    """Fill one connected piece without the model, if its surroundings are plain."""
    window = _window(box, TELEA_RADIUS + 1, covered.shape)
    top, left = window[0].start, window[1].start
    piece = np.zeros(covered[window].shape, np.uint8)
    x, y, w, h = box
    piece[y - top : y - top + h, x - left : x - left + w] = shape

    near = cv2.dilate(piece, np.ones((2 * RING + 1, 2 * RING + 1), np.uint8))
    ys, xs = np.nonzero((near > 0) & (covered[window] == 0) & (piece == 0))
    if len(xs) < FEWEST:
        return False
    colors = source[window][ys, xs].astype(np.float32)
    own = piece > 0

    median = np.median(colors, axis=0)
    stray = np.abs(colors - median)
    if stray.max() <= PLAIN or (stray.mean(axis=0).max() < 2 and stray.max() <= LINE):
        output[window][own] = median.astype(np.uint8)
        return True

    plane = np.column_stack([xs, ys, np.ones(len(xs))]).astype(np.float32)
    fit = plane @ np.linalg.lstsq(plane, colors, rcond=None)[0]
    stray = np.abs(colors - fit)
    if stray.mean(axis=0).max() < FLAT and stray.max() <= LINE and _is_smooth(source[window], near, covered[window]):
        holes = ((covered[window] > 0) | own).astype(np.uint8)
        smooth = cv2.inpaint(source[window], holes, TELEA_RADIUS, cv2.INPAINT_TELEA)
        output[window][own] = smooth[own]
        return True
    return False


def _is_smooth(patch: np.ndarray, near: np.ndarray, covered: np.ndarray) -> bool:
    """Whether neighbouring pixels barely differ, unlike in fine screentone."""
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ring = (near > 0) & (covered == 0)
    pairs = ring[:, 1:] & ring[:, :-1]
    if not pairs.any():
        return False
    return float(np.abs(np.diff(gray, axis=1))[pairs].mean()) < 3.0


def _window(box, by: int, shape) -> tuple[slice, slice]:
    x, y, w, h = box
    return np.s_[max(0, y - by) : min(shape[0], y + h + by), max(0, x - by) : min(shape[1], x + w + by)]

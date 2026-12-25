"""Finding lettering with the model trained in letter_segmentation/."""

import cv2
import numpy as np

PAGE_HEIGHT = 1170  # px, of the pages it was trained on
SIDE = 512  # px, of the crops it was trained on
STEP = 32  # what the sides of its input must be a multiple of


class LetterFinder:
    def __init__(self, session):
        self.session = session

    def __call__(self, image: np.ndarray, region: np.ndarray) -> np.ndarray:
        """Letters in and around `region`, a page-sized mask (0/255), on a BGR page."""
        scale = PAGE_HEIGHT / image.shape[0]
        slices, sizes = [], []
        for low, high, limit in _extents(region):
            size = max(SIDE, int(np.ceil((high - low) * scale / STEP) + 2) * STEP)
            length = round(size / scale)
            start = min(max((low + high - length) // 2, 0), max(limit - length, 0))
            slices.append(slice(start, start + length))
            sizes.append((size, length))
        window = tuple(slices)
        (height, down), (width, across) = sizes

        crop, inside = image[window], (region[window] > 0).astype(np.uint8) * 255
        # Past the edge of the page it is white, as in training.
        border = (0, down - crop.shape[0], 0, across - crop.shape[1], cv2.BORDER_CONSTANT)
        planes = np.dstack(
            [
                cv2.resize(
                    cv2.copyMakeBorder(crop, *border, value=(255, 255, 255)),
                    (width, height),
                    interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC,
                ),
                cv2.resize(
                    cv2.copyMakeBorder(inside, *border, value=0),
                    (width, height),
                    interpolation=cv2.INTER_NEAREST,
                ),
            ]
        )
        batch = planes.transpose(2, 0, 1)[None].astype(np.float32) / 255
        logits = self.session.run(None, {"planes": batch})[0][0, 0]
        # Enlarged before it is cut off, for smooth edges.
        logits = cv2.resize(logits, (across, down), interpolation=cv2.INTER_LINEAR)
        found = np.zeros(region.shape, bool)
        found[window] = logits[: crop.shape[0], : crop.shape[1]] > 0
        return found


def _extents(region: np.ndarray) -> list[tuple[int, int, int]]:
    """First and last row and column of the region, and how many there are on the page."""
    return [
        (int(places.min()), int(places.max()) + 1, limit)
        for places, limit in zip(np.nonzero(region), region.shape)
    ]

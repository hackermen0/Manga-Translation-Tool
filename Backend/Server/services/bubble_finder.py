"""Finding a page's speech bubbles, without the detector's false ones."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np

import dependencies

# Share of a region that makes it count as inside another, or as covered by others.
MOSTLY = 0.9
# Two parts of a joined region may overlap this much, as share of the smaller one.
TOUCHING = 0.2


def find_bubbles(image_path: str) -> list[dict]:
    """The detector's bubbles, numbered from 1, that hold lettering and aren't found twice."""
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError("the original image could not be read")
    found = dependencies.get_bubble_detector().process_page(image_path, conf=0.2)["bubbles"]

    find_letters = dependencies.get_letter_finder()
    if find_letters is not None:
        found = [b for b in found if _has_letters(image, b["mask"], find_letters)]
    joined = _joined([b["mask"] > 0 for b in found])
    kept = [b for i, b in enumerate(found) if i not in joined]
    return [{**b, "bubble_id": i} for i, b in enumerate(kept, start=1)]


def _has_letters(image: np.ndarray, mask: np.ndarray, find_letters) -> bool:
    """False for a piece of artwork taken for a bubble. Dots, as in "……", are lettering."""
    return bool(mask.any()) and bool((find_letters(image, mask) & (mask > 0)).any())


def _joined(masks: list[np.ndarray]) -> set[int]:
    """Which regions are only two or more of the other ones taken together."""
    sizes = [int(mask.sum()) for mask in masks]
    joined = set()
    for i, whole in enumerate(masks):
        parts = [
            j
            for j, mask in enumerate(masks)
            if sizes[j] < sizes[i] and (mask & whole).sum() >= MOSTLY * sizes[j]
        ]
        apart = all(
            (masks[a] & masks[b]).sum() <= TOUCHING * min(sizes[a], sizes[b])
            for n, a in enumerate(parts)
            for b in parts[n + 1 :]
        )
        if len(parts) < 2 or not apart:
            continue
        covered = np.any([masks[j] for j in parts], axis=0) & whole
        if covered.sum() >= MOSTLY * sizes[i]:
            joined.add(i)
    return joined

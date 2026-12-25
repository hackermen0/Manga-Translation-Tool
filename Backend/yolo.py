"""Run a YOLO detection or segmentation model exported to ONNX.

Prepares the page and reads the output the way Ultralytics does, so the results
are the same as with its own package, which needs PyTorch.
"""

from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

from onnx_session import open_model

STRIDE = 32  # page sides must divide by this
MOST_OVERLAP = 0.7  # above this, two boxes are taken for the same thing
MOST_FOUND = 300
GREY = (114, 114, 114)


class Found(NamedTuple):
    """What was found, surest first."""

    boxes: np.ndarray  # x1, y1, x2, y2 in page pixels
    scores: np.ndarray
    masks: list[np.ndarray]  # 0 or 1, at the size the model saw; empty for detection models


class Yolo:
    def __init__(self, model_path: str | Path):
        self.session = open_model(model_path)
        self.input = self.session.get_inputs()[0].name

    def find(self, image: np.ndarray, size: int, conf: float) -> Found:
        """Search a BGR page, shrunk or enlarged so that its longer side is `size`."""
        padded, scale, (left, top) = fit_page(image, size)
        pixels = padded[..., ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255
        output = self.session.run(None, {self.input: pixels})

        # One row for each candidate: centre x, centre y, width, height, score, mask weights.
        rows = output[0][0].T
        rows = rows[rows[:, 4] > conf]
        half = rows[:, 2:4] / 2
        boxes = np.concatenate([rows[:, :2] - half, rows[:, :2] + half], axis=1)
        keep = drop_repeats(boxes, rows[:, 4])
        boxes, rows = boxes[keep], rows[keep]

        masks = []
        if len(output) > 1:
            masks = draw_masks(output[1][0], rows[:, 5:], boxes, padded.shape[:2])
            keep = [i for i, mask in enumerate(masks) if mask.any()]
            boxes, rows, masks = boxes[keep], rows[keep], [masks[i] for i in keep]

        height, width = image.shape[:2]
        boxes = (boxes - [left, top, left, top]) / scale
        boxes = boxes.clip(0, [width, height, width, height])
        return Found(boxes, rows[:, 4], masks)


def fit_page(image: np.ndarray, size: int) -> tuple[np.ndarray, float, tuple[int, int]]:
    """The page at the model's size with a thin grey border, its scale, and the left and top border."""
    height, width = image.shape[:2]
    scale = min(size / height, size / width)
    new = (round(width * scale), round(height * scale))
    if new != (width, height):
        image = cv2.resize(image, new, interpolation=cv2.INTER_LINEAR)
    x, y = ((size - side) % STRIDE / 2 for side in new)
    # An odd border gets its extra pixel on the right or at the bottom.
    left, right, top, bottom = (round(b) for b in (x - 0.1, x + 0.1, y - 0.1, y + 0.1))
    padded = cv2.copyMakeBorder(
        image, top, bottom, left, right, cv2.BORDER_CONSTANT, value=GREY
    )
    return padded, scale, (left, top)


def drop_repeats(boxes: np.ndarray, scores: np.ndarray) -> list[int]:
    """Which boxes to keep, surest first, when many of them mark the same thing."""
    order = np.argsort(-scores, kind="stable")
    areas = np.prod(boxes[:, 2:] - boxes[:, :2], axis=1)
    keep = []
    while len(order) and len(keep) < MOST_FOUND:
        best, order = order[0], order[1:]
        keep.append(int(best))
        shared = np.minimum(boxes[best, 2:], boxes[order, 2:]) - np.maximum(
            boxes[best, :2], boxes[order, :2]
        )
        shared = shared.clip(0).prod(axis=1)
        overlap = shared / (areas[best] + areas[order] - shared)
        order = order[overlap <= MOST_OVERLAP]
    return keep


def draw_masks(
    shapes: np.ndarray, weights: np.ndarray, boxes: np.ndarray, page: tuple[int, int]
) -> list[np.ndarray]:
    """Mix the model's basic shapes into one mask for each box, cut off at the box."""
    count, height, width = shapes.shape
    mixed = (weights @ shapes.reshape(count, -1)).reshape(-1, height, width)
    shrink = [width / page[1], height / page[0]] * 2
    masks = []
    for mask, box in zip(mixed, np.round((boxes * shrink).clip(0)).astype(int)):
        x1, y1, x2, y2 = box
        inside = np.zeros_like(mask)
        inside[y1:y2, x1:x2] = mask[y1:y2, x1:x2]
        full = cv2.resize(inside, page[::-1], interpolation=cv2.INTER_LINEAR)
        masks.append((full > 0).astype(np.uint8))
    return masks

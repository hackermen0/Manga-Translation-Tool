"""Finding lettering in the artwork, outside the speech bubbles."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np

import dependencies
from sfx_detection.masker import extract_sfx_mask_and_contours


def find_sfx(image: np.ndarray, bubble_masks: list[np.ndarray]) -> list[list[dict]]:
    """Polygons ({x, y} points) around the sound effects on a BGR page."""
    # White out the bubbles so the text detector only sees the artwork.
    masked_image = image.copy()
    for mask in bubble_masks:
        masked_image[mask > 0] = [255, 255, 255]

    result = dependencies.get_text_detector().predict(
        source=masked_image, conf=0.25, verbose=False
    )[0]
    text_boxes = []
    if result.boxes is not None:
        text_boxes = [
            box.xyxy[0].cpu().numpy().astype(float).tolist() for box in result.boxes
        ]

    sfx = extract_sfx_mask_and_contours(
        image_bgr=image,
        speech_bubble_masks=bubble_masks,
        yolo_boxes=text_boxes,
        padding=8,
        block_size=11,
        C=2,
        min_area=5,
        dilation_kernel_size=3,
        overlap_threshold=0.05,
    )
    return [region["points"] for region in sfx["sfx_regions"]]


def find_page_sfx(image_path: str, known_bubbles: list[list[tuple]]) -> list[list[dict]]:
    """The same for a page file, whose speech bubbles are looked for first.

    `known_bubbles` are polygons already on the page, which may have been drawn
    or moved by hand; nothing in them is taken for a sound effect.
    """
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError("the original image could not be read")
    detected = dependencies.get_bubble_detector().process_page(image_path, conf=0.2)
    masks = [b["mask"] for b in detected["bubbles"]]
    for points in known_bubbles:
        mask = np.zeros(image.shape[:2], np.uint8)
        if len(points) >= 3:
            cv2.fillPoly(mask, [np.array(points, dtype=np.int32)], 255)
        masks.append(mask)
    return find_sfx(image, masks)

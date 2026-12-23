"""Speech bubble and sound effect detection."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

import dependencies
from services import workspace_store as store

router = APIRouter(prefix="/api/workspace")


def _to_frontend_bubble(bubble_id: int, points: list[dict], is_sfx: bool) -> dict:
    return {
        "id": bubble_id,
        "points": points,
        "ja_text": "",
        "en_text": "",
        "is_sfx": is_sfx,
    }


def _save_detection(workspace_id: str, state: dict, page: dict, bubbles: list[dict]) -> dict:
    page["bubbles"] = bubbles
    page["detected"] = True
    store.save_state(workspace_id, state)
    return {"status": "success", "bubbles": bubbles}


@router.post("/{workspace_id}/page/{page_id}/detect")
async def detect_bubbles(workspace_id: str, page_id: str):
    state, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)

    payload = dependencies.get_bubble_detector().process_page(str(image_path), conf=0.2)
    bubbles = [
        _to_frontend_bubble(b["bubble_id"], b["points"], is_sfx=False)
        for b in payload["bubbles"]
    ]
    return _save_detection(workspace_id, state, page, bubbles)


@router.post("/{workspace_id}/page/{page_id}/detect-sfx")
async def detect_sfx(workspace_id: str, page_id: str):
    """Detect bubbles, then look for text in whatever artwork lies outside them."""
    from sfx_detection.masker import extract_sfx_mask_and_contours

    state, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)

    image = cv2.imread(str(image_path))
    if image is None:
        raise HTTPException(status_code=500, detail="Failed to load image")

    detected = dependencies.get_bubble_detector().process_page(str(image_path), conf=0.2)
    bubble_masks = [b["mask"] for b in detected["bubbles"]]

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

    bubbles = [
        _to_frontend_bubble(b["bubble_id"], b["points"], is_sfx=False)
        for b in detected["bubbles"]
    ]
    for next_id, region in enumerate(sfx["sfx_regions"], start=len(bubbles) + 1):
        bubbles.append(_to_frontend_bubble(next_id, region["points"], is_sfx=True))
    return _save_detection(workspace_id, state, page, bubbles)

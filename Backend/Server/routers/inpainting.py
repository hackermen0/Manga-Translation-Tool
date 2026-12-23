"""Erasing the original lettering from bubbles and artwork."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

import dependencies
from models import BubbleUpdateModel, InpaintPayload
from services import workspace_store as store

router = APIRouter(prefix="/api/workspace")


def bubble_to_mask(
    bubble: BubbleUpdateModel, height: int, width: int, border_erosion: int
) -> dict | None:
    """Rasterise an edited bubble polygon, or None if it lies off the page."""
    points = np.array([[pt.x, pt.y] for pt in bubble.points], dtype=np.int32)
    x, y, box_w, box_h = cv2.boundingRect(points)
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(width, x + box_w), min(height, y + box_h)
    if x2 <= x1 or y2 <= y1:
        return None

    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(mask, [points], 255)
    if border_erosion > 0:
        # Shrink the mask so the fill does not eat into the bubble outline.
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.dilate(mask, kernel, iterations=1)
        mask = cv2.erode(mask, kernel, iterations=border_erosion)

    return {
        "bubble_id": bubble.id,
        "bbox": {"x1": int(x1), "y1": int(y1), "x2": int(x2), "y2": int(y2)},
        "mask": mask,
        "area_px": int((mask > 0).sum()),
    }


def _save_inpainted(workspace_id, state, page, payload: InpaintPayload, image) -> dict:
    path = store.inpainted_image_path(workspace_id, page)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), image)

    url = f"/workspaces/{workspace_id}/inpainted/{path.name}"
    page["inpainted_url"] = url
    page["bubbles"] = [b.model_dump() for b in payload.bubbles]
    store.save_state(workspace_id, state)
    return {"status": "success", "inpainted_url": url}


@router.post("/{workspace_id}/page/{page_id}/inpaint")
async def run_page_inpaint(workspace_id: str, page_id: str, payload: InpaintPayload):
    state, page = store.load_page(workspace_id, page_id)
    if not page.get("detected", False):
        raise HTTPException(
            status_code=400, detail="Speech bubble detection must be run before inpainting."
        )

    image_path = store.original_image_path(workspace_id, page)
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Original image not found.")
    image = cv2.imread(str(image_path))
    if image is None:
        raise HTTPException(status_code=500, detail="Failed to load image.")
    height, width = image.shape[:2]

    masks = [
        bubble_to_mask(b, height, width, payload.border_erosion)
        for b in payload.bubbles
        if b.points and not b.is_sfx
    ]

    try:
        cleaned = dependencies.get_manga_cleaner().generate_clean_page(
            str(image_path), [m for m in masks if m is not None]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inpainting failed: {str(e)}")
    return _save_inpainted(workspace_id, state, page, payload, cleaned)


@router.post("/{workspace_id}/page/{page_id}/inpaint-sfx")
async def run_page_sfx_inpaint(workspace_id: str, page_id: str, payload: InpaintPayload):
    from services.sfx_inpainting import erase_sfx

    state, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Original image not found.")

    # Build on top of the cleaned bubbles when that step has already run.
    cleaned_path = store.inpainted_image_path(workspace_id, page)
    image = cv2.imread(str(cleaned_path if cleaned_path.exists() else image_path))
    if image is None:
        raise HTTPException(status_code=500, detail="Failed to load image.")

    try:
        session = dependencies.get_lama_session()
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to load LaMa ONNX model session: {str(e)}"
        )

    regions = [
        [{"x": float(pt.x), "y": float(pt.y)} for pt in b.points]
        for b in payload.bubbles
        if b.points and b.is_sfx
    ]
    try:
        image = erase_sfx(image, regions, session)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Inference error during SFX inpainting: {str(e)}"
        )
    return _save_inpainted(workspace_id, state, page, payload, image)

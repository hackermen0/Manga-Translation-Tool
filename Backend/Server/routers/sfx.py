"""Measuring how the page's Japanese sound effects are drawn."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException
# pyrefly: ignore [missing-import]
from fastapi.concurrency import run_in_threadpool

import dependencies
from models import BubblesPayload
from services import workspace_store as store
from services.page_eraser import polygon_region
from sfx_style.measure import measure

router = APIRouter(prefix="/api/workspace")


@router.post("/{workspace_id}/page/{page_id}/sfx-style")
async def read_sfx_styles(workspace_id: str, page_id: str, payload: BubblesPayload):
    """The style of each given sound effect. Nothing is saved; the editor applies them."""
    _, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Original image not found.")
    styles = await run_in_threadpool(_measure_all, str(image_path), payload)
    return {"status": "success", "styles": styles}


def _measure_all(image_path: str, payload: BubblesPayload) -> list[dict]:
    image = cv2.imread(image_path)
    if image is None:
        raise HTTPException(status_code=500, detail="Failed to load image")
    find_letters = dependencies.get_letter_finder()
    styles = []
    for bubble in payload.bubbles:
        region = polygon_region([(p.x, p.y) for p in bubble.points], image.shape, is_sfx=True)
        if region is None:
            continue
        style = measure(image, region.mask, find_letters)
        # Kept relative to the region, so the lettering moves along with it.
        left = min(p.x for p in bubble.points)
        top = min(p.y for p in bubble.points)
        for point in style["spine"]:
            point["x"] = round(point["x"] - left, 1)
            point["y"] = round(point["y"] - top, 1)
        styles.append(
            {
                "id": bubble.id,
                "kind": style.pop("kind"),
                "confident": style.pop("confident"),
                "style": style,
            }
        )
    return styles

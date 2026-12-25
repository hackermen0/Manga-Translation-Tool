"""Speech bubble and sound effect detection."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

import dependencies
from services import workspace_store as store
from services.sfx_finder import find_sfx

router = APIRouter(prefix="/api/workspace")


def _to_frontend_bubble(bubble_id: int, points: list[dict], is_sfx: bool) -> dict:
    return {
        "id": bubble_id,
        "points": points,
        "ja_text": "",
        "en_text": "",
        "is_sfx": is_sfx,
    }


def _save_detection(
    workspace_id: str, page_id: str, bubbles: list[dict], sfx_searched: bool
) -> dict:
    with store.edit_page(workspace_id, page_id) as page:
        page["bubbles"] = bubbles
        page["detected"] = True
        # Lets cleaning know whether marked sound effects are all, or just hand-drawn ones.
        page["sfx_searched"] = sfx_searched
    return {"status": "success", "bubbles": bubbles}


@router.post("/{workspace_id}/page/{page_id}/detect")
async def detect_bubbles(workspace_id: str, page_id: str):
    _, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)

    payload = dependencies.get_bubble_detector().process_page(str(image_path), conf=0.2)
    bubbles = [
        _to_frontend_bubble(b["bubble_id"], b["points"], is_sfx=False)
        for b in payload["bubbles"]
    ]
    return _save_detection(workspace_id, page_id, bubbles, sfx_searched=False)


@router.post("/{workspace_id}/page/{page_id}/detect-sfx")
async def detect_sfx(workspace_id: str, page_id: str):
    """Detect bubbles, then look for text in whatever artwork lies outside them."""
    _, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)

    image = cv2.imread(str(image_path))
    if image is None:
        raise HTTPException(status_code=500, detail="Failed to load image")

    detected = dependencies.get_bubble_detector().process_page(str(image_path), conf=0.2)
    found = find_sfx(image, [b["mask"] for b in detected["bubbles"]])

    bubbles = [
        _to_frontend_bubble(b["bubble_id"], b["points"], is_sfx=False)
        for b in detected["bubbles"]
    ]
    for next_id, points in enumerate(found, start=len(bubbles) + 1):
        bubbles.append(_to_frontend_bubble(next_id, points, is_sfx=True))
    return _save_detection(workspace_id, page_id, bubbles, sfx_searched=True)

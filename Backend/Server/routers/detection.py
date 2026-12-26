"""Speech bubble and sound effect detection."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

from services import workspace_store as store
from services.bubble_finder import find_bubbles
from services.detection_merge import only_new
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


@router.post("/{workspace_id}/page/{page_id}/detect")
async def detect_bubbles(workspace_id: str, page_id: str):
    """Look for speech bubbles, and add those that are not on the page yet."""
    return _add(workspace_id, page_id, _find(workspace_id, page_id, with_sfx=False), False)


@router.post("/{workspace_id}/page/{page_id}/detect-sfx")
async def detect_sfx(workspace_id: str, page_id: str):
    """The same, also for text in whatever artwork lies outside the bubbles."""
    return _add(workspace_id, page_id, _find(workspace_id, page_id, with_sfx=True), True)


@router.post("/{workspace_id}/page/{page_id}/detect-reset")
async def reset_detection(workspace_id: str, page_id: str):
    """Replace everything on the page with what detection finds."""
    _, page = store.load_page(workspace_id, page_id)
    with_sfx = page.get("sfx_searched", any(b.get("is_sfx") for b in page.get("bubbles", [])))
    found = _find(workspace_id, page_id, with_sfx)
    with store.edit_page(workspace_id, page_id) as page:
        page["bubbles"] = []
        page["detected"] = False
    # What was deleted comes back, but stays on record in case the reset is undone.
    return _add(workspace_id, page_id, found, with_sfx, with_deleted=True)


def _find(workspace_id: str, page_id: str, with_sfx: bool) -> list[tuple[list[dict], bool]]:
    """Outlines, each with whether it is a sound effect."""
    _, page = store.load_page(workspace_id, page_id)
    image_path = store.original_image_path(workspace_id, page)
    image = cv2.imread(str(image_path)) if with_sfx else None
    if with_sfx and image is None:
        raise HTTPException(status_code=500, detail="Failed to load image")
    bubbles = find_bubbles(str(image_path))
    sfx = find_sfx(image, [b["mask"] for b in bubbles]) if with_sfx else []
    return [(b["points"], False) for b in bubbles] + [(points, True) for points in sfx]


def _add(
    workspace_id: str, page_id: str, found: list[tuple[list[dict], bool]], with_sfx: bool,
    with_deleted: bool = False,
) -> dict:
    with store.edit_page(workspace_id, page_id) as page:
        deleted = [] if with_deleted else page.get("deleted", [])
        bubbles = page.setdefault("bubbles", [])
        there = [b["points"] for b in bubbles]
        added = []
        next_id = max((b["id"] for b in bubbles), default=0) + 1
        for is_sfx in (False, True):
            outlines = [points for points, sfx in found if sfx == is_sfx]
            for points in only_new(outlines, there, deleted):
                added.append(_to_frontend_bubble(next_id + len(added), points, is_sfx))
        bubbles += added
        # Lets cleaning know whether marked sound effects are all, or just hand-drawn ones.
        if with_sfx:
            page["sfx_searched"] = True
        elif not page.get("detected"):
            page["sfx_searched"] = False
        else:
            # Older pages don't say, but those with sound effects were most likely searched.
            page.setdefault("sfx_searched", any(b.get("is_sfx") for b in bubbles))
        page["detected"] = True
    return {"status": "success", "bubbles": bubbles, "added": [b["id"] for b in added]}

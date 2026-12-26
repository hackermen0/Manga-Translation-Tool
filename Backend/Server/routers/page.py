"""Saving a page's edits and serving its images."""

import base64
from pathlib import Path

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

from models import BubblesPayload, StrokesPayload
from services import workspace_store as store
from services.detection_merge import remember_deleted

router = APIRouter(prefix="/api/workspace")


@router.put("/{workspace_id}/page/{page_id}/bubbles")
@router.put("/{workspace_id}/page/{page_id}/typesetting")
async def update_bubbles(workspace_id: str, page_id: str, payload: BubblesPayload):
    """Typesetting styles live on the bubbles, so both routes save the same data."""
    with store.edit_page(workspace_id, page_id) as page:
        page["bubbles"] = [b.model_dump() for b in payload.bubbles]
        if payload.deleted:
            remember_deleted(page, [p.model_dump() for p in payload.deleted])
    return {"status": "success"}


@router.put("/{workspace_id}/page/{page_id}/strokes")
async def update_strokes(workspace_id: str, page_id: str, payload: StrokesPayload):
    with store.edit_page(workspace_id, page_id) as page:
        page["redrawingStrokes"] = [s.model_dump() for s in payload.strokes]
    return {"status": "success"}


def _as_data_url(path: Path, missing_message: str) -> dict:
    if not path.exists():
        raise HTTPException(status_code=404, detail=missing_message)
    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    return {"status": "success", "base64": f"data:image/png;base64,{encoded}"}


@router.get("/{workspace_id}/page/{page_id}/original-base64")
async def get_original_base64(workspace_id: str, page_id: str):
    _, page = store.load_page(workspace_id, page_id)
    return _as_data_url(
        store.original_image_path(workspace_id, page), "Original image not found."
    )


@router.get("/{workspace_id}/page/{page_id}/inpainted-base64")
async def get_inpainted_base64(workspace_id: str, page_id: str):
    """Falls back to the original image when the page has not been cleaned yet."""
    _, page = store.load_page(workspace_id, page_id)
    if page.get("inpainted_url"):
        filename = Path(page["inpainted_url"]).name
        path = store.session_dir(workspace_id) / "inpainted" / filename
    else:
        path = store.original_image_path(workspace_id, page)
    return _as_data_url(path, "Image not found.")

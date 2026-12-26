"""Erasing the original lettering from bubbles and artwork."""

import asyncio

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException
# pyrefly: ignore [missing-import]
from fastapi.concurrency import run_in_threadpool

import dependencies
from models import BubbleUpdateModel, InpaintPayload
from services.detection_merge import only_new
from services import workspace_store as store
from services.page_eraser import erase_page, polygon_region
from services.sfx_finder import find_page_sfx

router = APIRouter(prefix="/api/workspace")

# One page at a time: each run uses every core, and must see the steps before it.
_running = asyncio.Lock()


@router.post("/{workspace_id}/page/{page_id}/inpaint")
async def run_page_inpaint(workspace_id: str, page_id: str, payload: InpaintPayload):
    _, page = store.load_page(workspace_id, page_id)
    if not page.get("detected", False):
        raise HTTPException(
            status_code=400, detail="Speech bubble detection must be run before inpainting."
        )
    return await _clean_page(workspace_id, page_id, payload, "bubbles")


@router.post("/{workspace_id}/page/{page_id}/inpaint-sfx")
async def run_page_sfx_inpaint(workspace_id: str, page_id: str, payload: InpaintPayload):
    return await _clean_page(workspace_id, page_id, payload, "sfx")


async def _clean_page(
    workspace_id: str, page_id: str, payload: InpaintPayload, step: str
) -> dict:
    """Run a step ("bubbles" or "sfx") along with those already done on the page.

    The page is always redrawn from its original, so the order of the steps
    and repeating them make no difference. Sound effects are looked for first if
    the page has none marked, or only ones drawn by hand; the new ones are returned as "found_sfx".
    """
    async with _running:
        _, page = store.load_page(workspace_id, page_id)
        image_path = store.original_image_path(workspace_id, page)
        if not image_path.exists():
            raise HTTPException(status_code=404, detail="Original image not found.")
        steps = {**_steps_done(page), step: True}
        with store.edit_page(workspace_id, page_id) as saved:
            saved["bubbles"] = [b.model_dump() for b in payload.bubbles]

        found: list[dict] = []
        try:
            marked = any(b.is_sfx for b in payload.bubbles)
            if step == "sfx" and not (marked and page.get("sfx_searched", True)):
                found = await run_in_threadpool(
                    _find_sfx, str(image_path), payload, page.get("deleted", [])
                )
                payload.bubbles += [BubbleUpdateModel(**b) for b in found]
            image = await run_in_threadpool(_erase, str(image_path), payload, steps)
        except dependencies.ModelMissing:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Inpainting failed: {str(e)}")

        path = store.inpainted_image_path(workspace_id, page)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(path), image):
            raise HTTPException(status_code=500, detail="Could not save the cleaned page.")
        with store.edit_page(workspace_id, page_id) as page:
            page["inpainted_url"] = f"/workspaces/{workspace_id}/inpainted/{path.name}"
            page["cleaned"] = steps
            if step == "sfx":
                page["sfx_searched"] = True
            page["bubbles"] += found
        return {"status": "success", "inpainted_url": page["inpainted_url"], "found_sfx": found}


def _steps_done(page: dict) -> dict:
    """Pages cleaned before steps were recorded count as having bubbles cleaned."""
    return page.get("cleaned") or {"bubbles": bool(page.get("inpainted_url")), "sfx": False}


def _find_sfx(image_path: str, payload: InpaintPayload, deleted: list) -> list[dict]:
    outlines = [[(p.x, p.y) for p in b.points] for b in payload.bubbles]
    first_id = max((b.id for b in payload.bubbles), default=0) + 1
    return [
        BubbleUpdateModel(id=first_id + i, points=points, is_sfx=True).model_dump()
        for i, points in enumerate(only_new(find_page_sfx(image_path, outlines), [], deleted))
    ]


def _erase(image_path: str, payload: InpaintPayload, steps: dict):
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError("the original image could not be read")
    regions = [
        polygon_region([(p.x, p.y) for p in b.points], image.shape, b.is_sfx, payload.border_erosion)
        for b in payload.bubbles
    ]
    return erase_page(
        image,
        [r for r in regions if r is not None],
        dependencies.get_lama_session,
        dependencies.get_letter_finder(),
        **steps,
    )

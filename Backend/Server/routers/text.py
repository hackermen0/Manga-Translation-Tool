"""OCR and translation of detected bubbles."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

import dependencies
from services import workspace_store as store

router = APIRouter(prefix="/api/workspace")


def to_translation_input(bubble: dict) -> dict:
    """The shape sent to the translator: id, bounding box, area and source text."""
    points = bubble.get("points", [])
    if points:
        xs = [p["x"] for p in points]
        ys = [p["y"] for p in points]
        x1, y1, x2, y2 = int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))
    else:
        x1 = y1 = x2 = y2 = 0
    return {
        "bubble_id": bubble["id"],
        "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
        "ja_text": bubble.get("ja_text", "").strip(),
        "area_px": (x2 - x1) * (y2 - y1),
        "is_sfx": bool(bubble.get("is_sfx")),
    }


@router.post("/{workspace_id}/page/{page_id}/ocr")
async def run_page_ocr(workspace_id: str, page_id: str):
    state, page = store.load_page(workspace_id, page_id)
    if not page.get("detected", False):
        raise HTTPException(
            status_code=400, detail="Speech bubble detection must be run before OCR."
        )

    bubbles = page.get("bubbles", [])
    if not bubbles:
        return {"status": "success", "bubbles": []}

    image_path = store.original_image_path(workspace_id, page)
    results = dependencies.get_ocr_processor().extract_page_texts(str(image_path), bubbles)
    text_by_id = {res["bubble_id"]: res["original_text"] for res in results}
    for bubble in bubbles:
        if bubble["id"] in text_by_id:
            bubble["ja_text"] = text_by_id[bubble["id"]]

    store.save_state(workspace_id, state)
    return {"status": "success", "bubbles": bubbles}


@router.post("/{workspace_id}/page/{page_id}/translate")
async def run_page_translate(workspace_id: str, page_id: str):
    state, page = store.load_page(workspace_id, page_id)
    if not page.get("detected", False):
        raise HTTPException(
            status_code=400, detail="Speech bubble detection must be run before translation."
        )

    bubbles = page.get("bubbles", [])
    if not bubbles:
        return {"status": "success", "bubbles": []}
    if not any(b.get("ja_text", "").strip() for b in bubbles):
        raise HTTPException(
            status_code=400, detail="OCR must be run before translation. No Japanese text found."
        )

    try:
        translated = dependencies.get_manga_translator().translate_page_bubbles(
            [to_translation_input(b) for b in bubbles],
            glossary=state.get("glossary", []),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Translation failed: {str(e)}")

    text_by_id = {
        item["bubble_id"]: item["en_text"]
        for item in translated
        if item.get("bubble_id") is not None and item.get("en_text", "").strip()
    }
    for bubble in bubbles:
        if bubble["id"] in text_by_id:
            bubble["en_text"] = text_by_id[bubble["id"]]

    store.save_state(workspace_id, state)
    return {"status": "success", "bubbles": bubbles}

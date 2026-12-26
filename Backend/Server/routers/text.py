"""OCR and translation of detected bubbles."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException
from PIL import Image

import dependencies
from models import TranslateRequest
from services import series_store
from services import translation_jobs as jobs
from services import workspace_store as store
from translation import plan, settings, usage
from translation.patience import Patience

router = APIRouter(prefix="/api/workspace")


@router.post("/{workspace_id}/page/{page_id}/ocr")
async def run_page_ocr(workspace_id: str, page_id: str):
    _, page = store.load_page(workspace_id, page_id)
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
    with store.edit_page(workspace_id, page_id) as page:
        for bubble in page["bubbles"]:
            if bubble["id"] in text_by_id:
                bubble["ja_text"] = text_by_id[bubble["id"]]
    return {"status": "success", "bubbles": page["bubbles"]}


@router.post("/{workspace_id}/page/{page_id}/translate")
def run_page_translate(workspace_id: str, page_id: str, payload: TranslateRequest | None = None):
    """
    Translate what has no translation yet, or what `again` or `bubble_id` asks for. If the page
    is already being translated, this waits for that instead. A status of "working" means it is
    not finished: call the GET route until it is.
    """
    _, page = store.load_page(workspace_id, page_id)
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

    request = payload or TranslateRequest()
    jobs.start(
        (workspace_id, page_id),
        lambda patience: _translate(workspace_id, page_id, request, patience),
    )
    return wait_for_translation(workspace_id, page_id)


@router.get("/{workspace_id}/page/{page_id}/translate")
def wait_for_translation(workspace_id: str, page_id: str):
    try:
        result = jobs.wait((workspace_id, page_id))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    if result is None:
        raise HTTPException(status_code=404, detail="This page is not being translated.")
    return result


@router.delete("/{workspace_id}/page/{page_id}/translate")
def stop_translation(workspace_id: str, page_id: str):
    jobs.stop((workspace_id, page_id))
    return {"status": "success"}


@router.post("/{workspace_id}/page/{page_id}/translate/full-price")
def translate_at_full_price(workspace_id: str, page_id: str):
    """Only this page, and only if it is waiting for a half-price answer."""
    jobs.use_full_price((workspace_id, page_id))
    return {"status": "success"}


def _translate(
    workspace_id: str, page_id: str, request: TranslateRequest, patience: Patience
) -> dict:
    state, page = store.load_page(workspace_id, page_id)
    chosen = settings.load()
    how = f"{chosen.model}{' with image' if chosen.send_image else ''}"
    todo = plan.make_plan(
        page["bubbles"], page.get("translations", []), how, chosen.send_image,
        again=request.again, only=request.bubble_id,
    )

    texts, spent = {}, None
    if todo.ask:
        image_path = store.original_image_path(workspace_id, page)
        with Image.open(image_path) as image:
            ordered = plan.reading_order(page["bubbles"], *image.size)
        ids = {b["id"] for b in todo.ask}
        texts, spent = dependencies.get_manga_translator().translate_page(
            [b for b in ordered if b["id"] in ids],
            glossary=plan.terms_in(series_store.of_chapter(workspace_id)["terms"], page["bubbles"]),
            image_path=image_path if chosen.send_image else None,
            context=plan.context_for(todo.ask, ordered),
            # Someone was not happy with this one, so it is worth a little more.
            careful=request.bubble_id is not None,
            patience=patience,
        )

    before = {b["id"]: b for b in page["bubbles"]}
    with store.edit_page(workspace_id, page_id) as page:
        for bubble in page["bubbles"]:
            english = todo.free.get(bubble["id"]) or texts.get(bubble["id"])
            # Bubbles changed while Gemini was working keep what the user made of them.
            if english and plan.unchanged(bubble, before.get(bubble["id"])):
                bubble["en_text"] = english
        page["translations"] = plan.remember(page.get("translations", []), todo.ask, texts, how)
    if spent:
        usage.log(
            chapter=state.get("name", workspace_id),
            page=page.get("original_filename") or page_id,
            model=chosen.model,
            image=chosen.send_image,
            texts=len(texts),
            skipped=len(todo.ask) - len(texts),
            **spent,
        )
    return {
        "status": "success",
        "bubbles": page["bubbles"],
        "translated": len(texts),
        "free": len(todo.free),
        "already": todo.already,
        "skipped": len(todo.ask) - len(texts),
        "spent": spent,
    }

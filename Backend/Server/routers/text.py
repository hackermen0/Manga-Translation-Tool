"""OCR and translation of detected bubbles."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException
from PIL import Image

import dependencies
from models import ReadRequest, TranslateRequest
from services import series_store
from services import translation_jobs as jobs
from services import workspace_store as store
from translation import plan, settings, story, translate, usage
from translation.patience import Patience

router = APIRouter(prefix="/api/workspace")


@router.post("/{workspace_id}/page/{page_id}/ocr")
async def run_page_ocr(workspace_id: str, page_id: str, payload: ReadRequest | None = None):
    """Read what has not been read yet, or what `again` or `bubble_id` asks for."""
    request = payload or ReadRequest()
    _, page = store.load_page(workspace_id, page_id)
    if not page.get("detected", False):
        raise HTTPException(
            status_code=400, detail="Speech bubble detection must be run before OCR."
        )

    bubbles = [
        b for b in page.get("bubbles", [])
        if (b["id"] == request.bubble_id if request.bubble_id is not None
            else request.again or not (b.get("ja_text") or b.get("en_text") or "").strip())
    ]
    if not bubbles:
        return {"status": "success", "bubbles": page.get("bubbles", [])}

    before = {b["id"]: b.get("ja_text") for b in bubbles}
    image_path = store.original_image_path(workspace_id, page)
    results = dependencies.get_ocr_processor().extract_page_texts(str(image_path), bubbles)
    text_by_id = {res["bubble_id"]: res["original_text"] for res in results}
    with store.edit_page(workspace_id, page_id) as page:
        for bubble in page["bubbles"]:
            # What the user typed in the meantime stays.
            if bubble["id"] in text_by_id and bubble.get("ja_text") == before[bubble["id"]]:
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


@router.get("/{workspace_id}/page/{page_id}/translate/preview")
def preview_translation(workspace_id: str, page_id: str):
    """What would be sent for this page, without sending it. A finished page is shown in full."""
    _, page = store.load_page(workspace_id, page_id)
    chosen = settings.load()
    rules = (page.get("bubbles", []), page.get("translations", []), _how(chosen), chosen.send_image)
    asked = plan.make_plan(*rules).ask
    is_finished = not asked
    asked = asked or plan.make_plan(*rules, again=True).ask
    if not asked or not any((b.get("ja_text") or "").strip() for b in page["bubbles"]):
        return {"request": None}
    request = translate.preview(**_what_to_send(workspace_id, page, asked, chosen))
    return {
        "request": request,
        "is_finished": is_finished,
        "texts": len(asked),
        "image": chosen.send_image,
        "model": (settings.find_model(chosen.model) or {}).get("name", chosen.model),
        "half_price": chosen.half_price,
        "dollars": usage.cost(
            chosen.model, request["tokens_in"], request["tokens_out"], chosen.half_price
        ),
    }


def _how(chosen: settings.TranslationSettings) -> str:
    return f"{chosen.model}{' with image' if chosen.send_image else ''}"


def _what_to_send(
    workspace_id: str, page: dict, asked: list[dict], chosen: settings.TranslationSettings
) -> dict:
    """The arguments of translate_page that decide what Gemini gets to see."""
    image_path = store.original_image_path(workspace_id, page)
    with Image.open(image_path) as image:
        ordered = plan.reading_order(page["bubbles"], *image.size)
    ids = {b["id"] for b in asked}
    known = series_store.knowledge(series_store.of_chapter(workspace_id)["series_id"])
    return {
        "entries": [b for b in ordered if b["id"] in ids],
        "glossary": plan.terms_in(known["terms"], page["bubbles"]),
        "image_path": image_path if chosen.send_image else None,
        "context": plan.context_for(asked, ordered),
        "background": _background(workspace_id, page, asked, known, chosen.send_image),
    }


def _background(
    workspace_id: str, page: dict, asked: list[dict], known: dict, with_image: bool
) -> list[str]:
    if all(b.get("is_sfx") for b in asked):
        return []
    state = store.load_state(workspace_id)
    # Chapters in the order of their names, so the last one is the one before this.
    chapters = series_store.chapters_of(state["series_id"])
    here = next(i for i, c in enumerate(chapters) if c["workspace_id"] == workspace_id)
    return story.background(
        known,
        plan.text_of(page["bubbles"]),
        summary=state.get("summary", ""),
        last_summary=chapters[here - 1]["summary"] if here else "",
        lines_before=_lines_before(workspace_id, state["pages"], page["page_id"]),
        with_looks=with_image,
    )


def _lines_before(workspace_id: str, pages: list[dict], page_id: str) -> list[str]:
    """The last English before a page, from the two pages in front of it."""
    here = next(i for i, p in enumerate(pages) if p["page_id"] == page_id)
    lines: list[str] = []
    for page in pages[max(0, here - 2) : here]:
        spoken = [
            b for b in page.get("bubbles", [])
            if not b.get("is_sfx") and (b.get("en_text") or "").strip()
        ]
        if spoken:
            with Image.open(store.original_image_path(workspace_id, page)) as image:
                spoken = plan.reading_order(spoken, *image.size)
        lines += [" ".join(b["en_text"].split()) for b in spoken]
    return lines[-story.LINES_BEFORE :]


def _translate(
    workspace_id: str, page_id: str, request: TranslateRequest, patience: Patience
) -> dict:
    state, page = store.load_page(workspace_id, page_id)
    chosen = settings.load()
    how = _how(chosen)
    todo = plan.make_plan(
        page["bubbles"], page.get("translations", []), how, chosen.send_image,
        again=request.again, only=request.bubble_id,
    )

    texts, spent = {}, None
    # Someone was not happy with this one, so it is worth a little more.
    careful = request.bubble_id is not None and any(
        (b.get("en_text") or "").strip() for b in todo.ask
    )
    if todo.ask:
        texts, spent = dependencies.get_manga_translator().translate_page(
            **_what_to_send(workspace_id, page, todo.ask, chosen),
            careful=careful,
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

"""Filling in what a series knows from the text of a chapter."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException
from PIL import Image

import dependencies
from services import series_store, series_suggestions
from services import translation_jobs as jobs
from services import workspace_store as store
from translation import plan, settings, suggest, usage
from translation.patience import Patience

router = APIRouter(prefix="/api")


def _job(workspace_id: str) -> tuple[str, str]:
    return workspace_id, "story"


def _text_of(workspace_id: str) -> tuple[dict, list[str], dict]:
    """The chapter, its lines, and what its series knows."""
    state = store.load_state(workspace_id)
    pages = []
    for page in state["pages"]:
        if any((b.get("ja_text") or "").strip() for b in page.get("bubbles", [])):
            with Image.open(store.original_image_path(workspace_id, page)) as image:
                ordered = plan.reading_order(page["bubbles"], *image.size)
            pages.append((str(int(page["page_id"].replace("page_", ""))), ordered))
    known = series_store.knowledge(series_store.of_chapter(workspace_id)["series_id"])
    return state, suggest.lines_of(pages), known


@router.get("/workspace/{workspace_id}/story/preview")
def preview(workspace_id: str):
    """How much of the chapter has been read, and what filling in from it would cost."""
    state, lines, known = _text_of(workspace_id)
    chosen = settings.load()
    tokens_in, tokens_out = suggest.estimate(lines, known)
    unread = [
        {"page_id": str(int(p["page_id"].replace("page_", ""))), "detected": p.get("detected", False)}
        for p in state["pages"]
        # A page that was searched and has no bubbles has nothing to read.
        if not (p.get("detected") and not p.get("bubbles"))
        and not any((b.get("ja_text") or "").strip() for b in p.get("bubbles", []))
    ]
    return {
        "pages": len(state["pages"]),
        "unread": unread,
        "lines": len(lines),
        "model": (settings.find_model(chosen.model) or {}).get("name", chosen.model),
        "half_price": chosen.half_price,
        "dollars": usage.cost(chosen.model, tokens_in, tokens_out, chosen.half_price),
    }


@router.post("/workspace/{workspace_id}/story")
def fill_in(workspace_id: str):
    """Ask for suggestions. They are kept until the user has looked at them."""
    _, lines, _ = _text_of(workspace_id)
    if not lines:
        raise HTTPException(status_code=400, detail="No text has been read in this chapter yet.")
    jobs.start(_job(workspace_id), lambda patience: _ask(workspace_id, patience))
    return wait(workspace_id)


@router.get("/workspace/{workspace_id}/story")
def wait(workspace_id: str):
    try:
        result = jobs.wait(_job(workspace_id))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    if result is None:
        raise HTTPException(status_code=404, detail="Nothing is being filled in for this chapter.")
    return result


@router.delete("/workspace/{workspace_id}/story")
def stop(workspace_id: str):
    jobs.stop(_job(workspace_id))
    return {"status": "success"}


@router.post("/workspace/{workspace_id}/story/full-price")
def at_full_price(workspace_id: str):
    jobs.use_full_price(_job(workspace_id))
    return {"status": "success"}


@router.get("/series/{series_id}/suggestions")
def waiting_suggestions(series_id: str):
    return {"suggestions": series_suggestions.waiting(series_id)}


@router.delete("/series/{series_id}/suggestions/{workspace_id}")
def forget_suggestions(series_id: str, workspace_id: str):
    series_suggestions.remove(series_id, workspace_id)
    return {"status": "success"}


def _ask(workspace_id: str, patience: Patience) -> dict:
    state, lines, known = _text_of(workspace_id)
    chosen = settings.load()
    name = state.get("name", workspace_id)
    reply, spent = dependencies.get_manga_translator().ask(
        *suggest.write_request(lines, known), max_output=suggest.MAX_OUTPUT, patience=patience
    )
    usage.log(
        chapter=name, page="characters and story", model=chosen.model, image=False,
        texts=len(lines), skipped=0, **spent,
    )
    found = suggest.read_suggestions(reply)
    if not found["characters"] and not found["summary"]:
        raise RuntimeError("Gemini sent back a reply that could not be read. Try again.")
    # The chapter may have been moved meanwhile, so its series is looked up again.
    series_id = series_store.of_chapter(workspace_id)["series_id"]
    series_suggestions.add(series_id, workspace_id, name, found)
    return {"status": "success", "spent": spent}

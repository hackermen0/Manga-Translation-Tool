import re
import uuid
import json
from pathlib import Path
from typing import List
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from config import WORKSPACES_DIR
from models import GlossaryPayload, ReorderRequest
from services import series_store
from services import workspace_store as store

router = APIRouter(prefix="/api/workspace")


def natural_sort_key(s: str) -> list:
    """
    Helper function to perform natural alphanumeric sorting on filenames.
    """
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r"(\d+)", s)]


@router.get("")
async def list_workspaces():
    """Every chapter on disk, the most recently edited first."""
    chapters = series_store.list_chapters()
    return {"workspaces": sorted(chapters, key=lambda c: c["updated_at"], reverse=True)}


@router.post("/create")
async def create_workspace(
    files: List[UploadFile] = File(...),
    name: str = Form(None),
    series_id: str = Form(None),
    series_name: str = Form(None),
):
    """
    Accepts a batch of manga pages, provisions a dedicated sandbox folder,
    saves the raw images, and generates the master tracking JSON.
    The chapter goes in the series with `series_id`, or in a new one called `series_name`.
    """
    if not files or len(files) == 0:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    if series_id:
        series_store.load(series_id)  # it must exist

    workspace_id = f"chapter_{uuid.uuid4().hex[:8]}"
    session_dir = store.session_dir(workspace_id)

    original_dir = session_dir / "original"
    inpainted_dir = session_dir / "inpainted"
    masks_dir = session_dir / "masks"

    original_dir.mkdir(parents=True, exist_ok=True)
    inpainted_dir.mkdir(parents=True, exist_ok=True)
    masks_dir.mkdir(parents=True, exist_ok=True)

    chapter_state = {
        "workspace_id": workspace_id,
        "name": name if name else workspace_id,
        "series_id": series_id,
        "pages": [],
    }

    try:
        sorted_files = sorted(files, key=lambda f: natural_sort_key(f.filename or ""))

        for index, file in enumerate(sorted_files):
            file_extension = Path(file.filename).suffix
            safe_filename = f"page_{str(index + 1).zfill(2)}{file_extension}"
            save_path = original_dir / safe_filename

            with open(save_path, "wb") as buffer:
                buffer.write(await file.read())

            chapter_state["pages"].append(
                {
                    "page_id": f"page_{str(index + 1).zfill(2)}",
                    "original_filename": file.filename,
                    "original_url": f"/workspaces/{workspace_id}/original/{safe_filename}",
                    "inpainted_url": None,
                    "bubbles": [],
                    "detected": False,
                }
            )

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to write uploaded files: {str(e)}"
        )

    if not series_id:
        series = series_store.create((series_name or "").strip() or chapter_state["name"])
        chapter_state["series_id"] = series["series_id"]
    store.save_state(workspace_id, chapter_state)

    return {
        "status": "success",
        "message": f"Workspace {workspace_id} created successfully with {len(files)} pages.",
        "workspace": _with_series(workspace_id, chapter_state),
    }


def _with_series(workspace_id: str, state: dict) -> dict:
    """The chapter as the editor wants it, with its series and the terms that holds."""
    series = series_store.of_chapter(workspace_id)
    return {
        **state,
        "series_id": series["series_id"],
        "series_name": series["name"],
        "glossary": series["terms"],
    }


@router.get("/{workspace_id}")
async def load_workspace(workspace_id: str):
    """A saved chapter, with everything on its pages."""
    state = store.load_state(workspace_id)
    return {"status": "success", "workspace": _with_series(workspace_id, state)}


@router.post("/{workspace_id}/reorder")
async def reorder_workspace(workspace_id: str, payload: ReorderRequest):
    session_dir = WORKSPACES_DIR / workspace_id
    state_file_path = session_dir / "chapter_data.json"

    if not state_file_path.exists():
        raise HTTPException(status_code=404, detail="Workspace not found.")

    with open(state_file_path, "r", encoding="utf-8") as f:
        chapter_state = json.load(f)

    pages_dict = {
        str(int(p["page_id"].replace("page_", ""))): p for p in chapter_state["pages"]
    }

    reordered_pages = []
    for frontend_id in payload.new_order:
        if frontend_id in pages_dict:
            reordered_pages.append(pages_dict[frontend_id])

    chapter_state["pages"] = reordered_pages

    with open(state_file_path, "w", encoding="utf-8") as f:
        json.dump(chapter_state, f, ensure_ascii=False, indent=2)

    return {"status": "success", "message": "Workspace reordered."}


@router.delete("/{workspace_id}/page/{page_id}")
async def delete_page(workspace_id: str, page_id: str):
    session_dir = WORKSPACES_DIR / workspace_id
    state_file_path = session_dir / "chapter_data.json"

    if not state_file_path.exists():
        raise HTTPException(status_code=404, detail="Workspace not found.")

    try:
        with open(state_file_path, "r", encoding="utf-8") as f:
            chapter_state = json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read workspace state: {str(e)}")

    target_index = -1
    for index, p in enumerate(chapter_state["pages"]):
        try:
            curr_id = str(int(p["page_id"].replace("page_", "")))
        except ValueError:
            curr_id = p["page_id"]
        
        if curr_id == page_id:
            target_index = index
            break

    if target_index == -1:
        raise HTTPException(status_code=404, detail="Page not found in workspace.")

    deleted_page = chapter_state["pages"].pop(target_index)

    try:
        original_url = deleted_page.get("original_url")
        if original_url:
            filename = Path(original_url).name
            original_file_path = session_dir / "original" / filename
            if original_file_path.exists():
                original_file_path.unlink()

        inpainted_url = deleted_page.get("inpainted_url")
        if inpainted_url:
            inpainted_url_clean = inpainted_url.split("?")[0]
            inpainted_filename = Path(inpainted_url_clean).name
            inpainted_file_path = session_dir / "inpainted" / inpainted_filename
            if inpainted_file_path.exists():
                inpainted_file_path.unlink()
    except Exception as e:
        print(f"Error deleting page files from disk: {e}")

    try:
        with open(state_file_path, "w", encoding="utf-8") as f:
            json.dump(chapter_state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save updated workspace state: {str(e)}")

    return {"status": "success", "message": f"Page {page_id} deleted successfully."}


@router.put("/{workspace_id}/glossary")
async def update_glossary(workspace_id: str, payload: GlossaryPayload):
    """Replaces the terms the translator must follow, for every chapter of the series."""
    terms = [entry.model_dump() for entry in payload.glossary]
    return {"status": "success", "glossary": series_store.set_terms(workspace_id, terms)}

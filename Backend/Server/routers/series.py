"""Series and the chapters in them."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter

from models import (
    ChapterUpdate,
    FaceRequest,
    Knowledge,
    NewSeries,
    SeriesFile,
    SeriesUpdate,
    TextChanges,
)
from services import series_faces, series_store, series_texts
from services import workspace_store as store

router = APIRouter(prefix="/api")


@router.get("/series")
def list_series():
    return {"series": series_store.list_series()}


@router.post("/series")
def create_series(payload: NewSeries):
    return {"status": "success", "series": series_store.create(payload.name, payload.language)}


@router.patch("/series/{series_id}")
def update_series(series_id: str, payload: SeriesUpdate):
    changes = payload.model_dump(exclude_none=True)
    return {"status": "success", "series": series_store.update(series_id, changes)}


@router.delete("/series/{series_id}")
def delete_series(series_id: str, chapters: int = 0):
    """`chapters` is how many the user agreed to delete with it."""
    series_store.delete(series_id, chapters)
    return {"status": "success"}


@router.get("/series/{series_id}/knowledge")
def load_knowledge(series_id: str):
    series_faces.remove_unused(series_id)
    return series_store.knowledge(series_id)


@router.put("/series/{series_id}/knowledge")
def save_knowledge(series_id: str, payload: Knowledge):
    series_store.update(series_id, payload.model_dump())
    return {"status": "success"}


@router.post("/series/{series_id}/face")
def cut_face(series_id: str, payload: FaceRequest):
    return {"face": series_faces.cut(series_id, **payload.model_dump())}


@router.get("/series/{series_id}/texts")
def every_text(series_id: str):
    return {"texts": series_texts.every_text(series_id)}


@router.post("/series/{series_id}/texts")
def change_texts(series_id: str, payload: TextChanges):
    return {"changed": series_texts.change(series_id, payload.model_dump()["changes"])}


@router.get("/series/{series_id}/export")
def export_series(series_id: str):
    """What the series knows, with its faces, in one file. No pages and no chapters."""
    known = series_store.knowledge(series_id)
    faces = [c["face"] for c in known["characters"] if c["face"]]
    return {"bubblewright_series": 1, **known, "faces": series_faces.pack(series_id, faces)}


@router.post("/series/{series_id}/import")
def read_series_file(series_id: str, payload: SeriesFile):
    """Check a file and keep its faces. The manager decides what to add to the series."""
    names = series_faces.unpack(series_id, payload.faces)
    known = Knowledge.model_validate(payload.model_dump()).model_dump()
    for character in known["characters"]:
        character["face"] = names.get(character["face"])
    return known


@router.patch("/workspace/{workspace_id}")
def update_chapter(workspace_id: str, payload: ChapterUpdate):
    """Rename a chapter, move it to another series, or change its summary."""
    if payload.series_id:
        series_store.move_chapter(workspace_id, payload.series_id)
    changes = payload.model_dump(include={"name", "summary"}, exclude_none=True)
    if changes:
        with store._lock:
            store.save_state(workspace_id, store.load_state(workspace_id) | changes)
    return {"status": "success"}


@router.delete("/workspace/{workspace_id}")
def delete_chapter(workspace_id: str):
    series_store.delete_chapter(workspace_id)
    return {"status": "success"}

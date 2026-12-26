"""Series and the chapters in them."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter

from models import ChapterUpdate, SeriesName
from services import series_store
from services import workspace_store as store

router = APIRouter(prefix="/api")


@router.get("/series")
def list_series():
    return {"series": series_store.list_series()}


@router.patch("/series/{series_id}")
def rename_series(series_id: str, payload: SeriesName):
    return {"status": "success", "series": series_store.rename(series_id, payload.name)}


@router.delete("/series/{series_id}")
def delete_series(series_id: str):
    series_store.delete(series_id)
    return {"status": "success"}


@router.patch("/workspace/{workspace_id}")
def update_chapter(workspace_id: str, payload: ChapterUpdate):
    """Rename a chapter or move it to another series."""
    if payload.series_id:
        series_store.move_chapter(workspace_id, payload.series_id)
    if payload.name:
        with store._lock:
            state = store.load_state(workspace_id)
            state["name"] = payload.name
            store.save_state(workspace_id, state)
    return {"status": "success"}

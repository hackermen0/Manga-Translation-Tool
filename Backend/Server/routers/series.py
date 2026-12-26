"""Series and the chapters in them."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter

from models import ChapterUpdate, NewSeries, SeriesUpdate
from services import series_store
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


@router.delete("/workspace/{workspace_id}")
def delete_chapter(workspace_id: str):
    series_store.delete_chapter(workspace_id)
    return {"status": "success"}

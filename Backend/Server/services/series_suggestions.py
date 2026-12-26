"""Suggestions that wait until the user has looked at them. They were paid for, so they are kept."""

import json
import os

from models import Knowledge
from services import series_store
from services import workspace_store as store

FILENAME = "suggestions.json"


def _load(series_id: str) -> dict:
    try:
        path = series_store.folder_of(series_id) / FILENAME
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def _save(series_id: str, waiting: dict) -> None:
    path = series_store.folder_of(series_id) / FILENAME
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(waiting, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(draft, path)


def add(series_id: str, workspace_id: str, chapter: str, found: dict) -> None:
    """Newer suggestions from the same chapter replace the ones that waited."""
    story = Knowledge.model_validate(found).model_dump()
    with store._lock:
        series_store.load(series_id)  # it must exist
        waiting = _load(series_id)
        waiting[workspace_id] = {"chapter": chapter, "story": story, "summary": found["summary"]}
        _save(series_id, waiting)


def waiting(series_id: str) -> list[dict]:
    series_store.load(series_id)
    return [{"workspace_id": key, **value} for key, value in _load(series_id).items()]


def remove(series_id: str, workspace_id: str) -> None:
    with store._lock:
        series_store.load(series_id)
        left = _load(series_id)
        if left.pop(workspace_id, None) is not None:
            _save(series_id, left)

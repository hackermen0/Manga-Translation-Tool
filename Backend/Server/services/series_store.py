"""Series: what the chapters of one manga share. Every chapter belongs to a series."""

import json
import os
import re
import uuid
from pathlib import Path

# pyrefly: ignore [missing-import]
from fastapi import HTTPException

import config
from services import workspace_store as store

FILENAME = "series.json"
# What a series knows about its story. All of it is for the translator.
KNOWLEDGE = ("characters", "relationships", "terms", "jokes", "notes")


def _folder(series_id: str) -> Path:
    if not re.fullmatch(r"series_[0-9a-f]{8}", series_id):
        raise HTTPException(status_code=404, detail="Series not found.")
    return config.WORKSPACES_DIR / "series" / series_id


def load(series_id: str) -> dict:
    path = _folder(series_id) / FILENAME
    with store._lock:
        if not path.exists():
            raise HTTPException(status_code=404, detail="Series not found.")
        return json.loads(path.read_text(encoding="utf-8"))


def save(series: dict) -> None:
    path = _folder(series["series_id"]) / FILENAME
    draft = path.with_suffix(".tmp")
    with store._lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(json.dumps(series, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(draft, path)  # so a crash never leaves half a series


def create(name: str, terms: list[dict] | None = None) -> dict:
    series = {
        "series_id": f"series_{uuid.uuid4().hex[:8]}",
        "name": name,
        "honorifics": True,
        "notes": "",
        "characters": [],
        "relationships": [],
        "terms": terms or [],
        "jokes": [],
    }
    save(series)
    return series


def rename(series_id: str, name: str) -> dict:
    with store._lock:
        series = load(series_id)
        series["name"] = name
        save(series)
    return series


def _exists(series_id: str | None) -> bool:
    try:
        return (_folder(series_id or "") / FILENAME).exists()
    except HTTPException:
        return False


def of_chapter(workspace_id: str) -> dict:
    """
    The series of a chapter. One made before there were series gets its own, which takes over
    its name and glossary.
    """
    with store._lock:
        state = store.load_state(workspace_id)
        if _exists(state.get("series_id")):
            return load(state["series_id"])
        series = create(state.get("name") or workspace_id, state.get("glossary"))
        _put_chapter_in(workspace_id, series["series_id"])
        return series


def _put_chapter_in(workspace_id: str, series_id: str) -> None:
    path = store.session_dir(workspace_id) / store.STATE_FILENAME
    edited = path.stat()
    state = store.load_state(workspace_id)
    state["series_id"] = series_id
    store.save_state(workspace_id, state)
    # Nothing on its pages changed, so it doesn't count as edited.
    os.utime(path, ns=(edited.st_atime_ns, edited.st_mtime_ns))


def set_terms(workspace_id: str, terms: list[dict]) -> list[dict]:
    with store._lock:
        series = of_chapter(workspace_id)
        series["terms"] = terms
        save(series)
    return terms


def move_chapter(workspace_id: str, series_id: str) -> None:
    """Put a chapter in another series. The one it leaves is removed if nothing is left in it."""
    with store._lock:
        load(series_id)  # it must exist
        old = of_chapter(workspace_id)
        if old["series_id"] == series_id:
            return
        _put_chapter_in(workspace_id, series_id)
        if not any(old.get(part) for part in KNOWLEDGE) and not chapters_of(old["series_id"]):
            delete(old["series_id"])


def delete(series_id: str) -> None:
    """Remove a series without chapters."""
    folder = _folder(series_id)
    with store._lock:
        load(series_id)
        if chapters_of(series_id):
            raise HTTPException(status_code=409, detail="Move its chapters to another series first.")
        for file in folder.iterdir():
            file.unlink()
        folder.rmdir()


def _natural(name: str) -> list:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def list_chapters() -> list[dict]:
    """Every chapter with its series, in the order of their names: chapter 2 comes before 10."""
    chapters = []
    for path in config.WORKSPACES_DIR.iterdir():
        file = path / store.STATE_FILENAME
        if not file.exists():
            continue
        try:
            state = json.loads(file.read_text(encoding="utf-8"))
            pages = state.get("pages", [])
            series_id = state.get("series_id")
            if not _exists(series_id):
                series_id = of_chapter(path.name)["series_id"]
            chapters.append(
                {
                    "workspace_id": path.name,
                    "series_id": series_id,
                    "name": state.get("name", path.name),
                    "pages_count": len(pages),
                    "cover_url": pages[0].get("original_url") if pages else None,
                    "updated_at": file.stat().st_mtime,
                }
            )
        except Exception as e:  # one damaged chapter must not hide the others
            print(f"Error loading workspace {path.name}: {e}")
    return sorted(chapters, key=lambda c: _natural(c["name"]))


def chapters_of(series_id: str) -> list[dict]:
    return [c for c in list_chapters() if c["series_id"] == series_id]


def list_series() -> list[dict]:
    """Every series with its chapters, the most recently edited first."""
    with store._lock:
        chapters = list_chapters()  # first, as this gives older chapters their series
        found = []
        for file in (config.WORKSPACES_DIR / "series").glob(f"*/{FILENAME}"):
            try:
                series = json.loads(file.read_text(encoding="utf-8"))
                own = [c for c in chapters if c["series_id"] == series["series_id"]]
                edited = [c["updated_at"] for c in own] or [file.stat().st_mtime]
                found.append(
                    {
                        "series_id": series["series_id"],
                        "name": series["name"],
                        "chapters": own,
                        "updated_at": max(edited),
                    }
                )
            except Exception as e:
                print(f"Error loading series {file.parent.name}: {e}")
    return sorted(found, key=lambda s: s["updated_at"], reverse=True)

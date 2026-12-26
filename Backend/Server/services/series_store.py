"""Series: what the chapters of one manga share. Every chapter belongs to a series."""

import json
import os
import re
import shutil
import uuid
from pathlib import Path

# pyrefly: ignore [missing-import]
from fastapi import HTTPException

import config
from models import Knowledge
from services import workspace_store as store

FILENAME = "series.json"
# What a series knows about its story. All of it is for the translator.
KNOWLEDGE = ("characters", "relationships", "terms", "jokes", "notes")


def folder_of(series_id: str) -> Path:
    if not re.fullmatch(r"series_[0-9a-f]{8}", series_id):
        raise HTTPException(status_code=404, detail="Series not found.")
    return config.WORKSPACES_DIR / "series" / series_id


def load(series_id: str) -> dict:
    path = folder_of(series_id) / FILENAME
    with store._lock:
        if not path.exists():
            raise HTTPException(status_code=404, detail="Series not found.")
        return json.loads(path.read_text(encoding="utf-8"))


def save(series: dict) -> None:
    path = folder_of(series["series_id"]) / FILENAME
    draft = path.with_suffix(".tmp")
    with store._lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(json.dumps(series, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(draft, path)  # so a crash never leaves half a series


def create(name: str, language: str = "ja", terms: list[dict] | None = None) -> dict:
    series = {
        "series_id": f"series_{uuid.uuid4().hex[:8]}",
        "name": name,
        "language": language,
        **Knowledge.model_validate({"terms": terms or []}).model_dump(),
    }
    save(series)
    return series


def update(series_id: str, changes: dict) -> dict:
    with store._lock:
        series = load(series_id)
        series.update(changes)
        save(series)
    return series


def knowledge(series_id: str) -> dict:
    """What the series knows, complete even if it was saved by an older version."""
    return Knowledge.model_validate(load(series_id)).model_dump()


def _exists(series_id: str | None) -> bool:
    try:
        return (folder_of(series_id or "") / FILENAME).exists()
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
        series = create(state.get("name") or workspace_id, terms=state.get("glossary"))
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


def delete(series_id: str, expected_chapters: int = 0) -> None:
    """
    Remove a series and its chapters for good. Refused if it has another number of chapters
    than the user agreed to lose.
    """
    folder = folder_of(series_id)
    if not folder.exists():
        raise HTTPException(status_code=404, detail="Series not found.")
    with store._lock:
        chapters = chapters_of(series_id)
        if len(chapters) != expected_chapters:
            raise HTTPException(
                status_code=409,
                detail=f"This series now has {len(chapters)} chapters. Close this and look again.",
            )
        _throw_away([store.session_dir(c["workspace_id"]) for c in chapters] + [folder])


def delete_chapter(workspace_id: str) -> None:
    """Remove a chapter for good. Its series stays, also without chapters."""
    with store._lock:
        if workspace_id not in [c["workspace_id"] for c in list_chapters()]:
            raise HTTPException(status_code=404, detail="Chapter not found.")
        _throw_away([store.session_dir(workspace_id)])


def _throw_away(folders: list[Path]) -> None:
    """All of them or none: they are moved out of the way first, and put back if one is in use."""
    bin_ = config.WORKSPACES_DIR / "deleted"
    bin_.mkdir(exist_ok=True)
    moved: list[tuple[Path, Path]] = []
    try:
        for folder in folders:
            there = bin_ / f"{folder.name}_{uuid.uuid4().hex[:8]}"
            folder.rename(there)
            moved.append((folder, there))
    except OSError as e:
        for folder, there in moved:
            there.rename(folder)
        raise HTTPException(
            status_code=409,
            detail="A file in it is in use, so nothing was deleted. "
            "Close other programs that show it, then try again.",
        ) from e
    shutil.rmtree(bin_, ignore_errors=True)  # what is still in use goes the next time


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
                    "summary": state.get("summary", ""),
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
                        "language": series.get("language", "ja"),
                        "chapters": own,
                        "updated_at": max(edited),
                    }
                )
            except Exception as e:
                print(f"Error loading series {file.parent.name}: {e}")
    return sorted(found, key=lambda s: s["updated_at"], reverse=True)

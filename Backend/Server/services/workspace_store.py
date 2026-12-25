"""Reading and writing the chapter_data.json file that backs each workspace."""

import json
import threading
from contextlib import contextmanager
from pathlib import Path

# pyrefly: ignore [missing-import]
from fastapi import HTTPException

import config

STATE_FILENAME = "chapter_data.json"

# Held from loading to saving, because translations are saved from another thread.
_lock = threading.RLock()


def session_dir(workspace_id: str) -> Path:
    return config.WORKSPACES_DIR / workspace_id


def load_state(workspace_id: str) -> dict:
    path = session_dir(workspace_id) / STATE_FILENAME
    if not path.exists():
        raise HTTPException(status_code=404, detail="Workspace not found.")
    with _lock, open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(workspace_id: str, state: dict) -> None:
    path = session_dir(workspace_id) / STATE_FILENAME
    with _lock, open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def find_page(state: dict, page_id: str) -> dict:
    """Pages are stored as "page_01"; the frontend addresses them as "1"."""
    for page in state["pages"]:
        if str(int(page["page_id"].replace("page_", ""))) == page_id:
            return page
    raise HTTPException(status_code=404, detail="Page not found.")


def load_page(workspace_id: str, page_id: str) -> tuple[dict, dict]:
    """Return (chapter state, page). The page is a live reference into the state."""
    state = load_state(workspace_id)
    return state, find_page(state, page_id)


@contextmanager
def edit_page(workspace_id: str, page_id: str):
    """
    Change one page: loads it, and saves it when the block ends. Slow work belongs before
    the block, so that whatever was saved in the meantime is kept.
    """
    with _lock:
        state, page = load_page(workspace_id, page_id)
        yield page
        save_state(workspace_id, state)


def original_image_path(workspace_id: str, page: dict) -> Path:
    return session_dir(workspace_id) / "original" / Path(page["original_url"]).name


def inpainted_image_path(workspace_id: str, page: dict) -> Path:
    """Where the cleaned version of a page is written."""
    stem = Path(page["original_url"]).stem
    return session_dir(workspace_id) / "inpainted" / f"{stem}_inpainted.png"

"""Pictures of characters, cut from the pages. They are kept in the folder of their series."""

import base64
import binascii
import io
import time
import uuid

# pyrefly: ignore [missing-import]
from fastapi import HTTPException
from PIL import Image

from services import series_store
from services import workspace_store as store

SIZE = 256  # pixels; a character is never shown larger
DAY = 24 * 60 * 60


def cut(series_id: str, workspace_id: str, page_id: str, x: float, y: float, size: float) -> str:
    """Save a square of a page as a face and return its file name."""
    if workspace_id not in [c["workspace_id"] for c in series_store.chapters_of(series_id)]:
        raise HTTPException(status_code=404, detail="That chapter is not in this series.")
    _, page = store.load_page(workspace_id, page_id)
    with Image.open(store.original_image_path(workspace_id, page)) as image:
        size = max(16, min(size, *image.size))
        left = max(0, min(x, image.width - size))
        top = max(0, min(y, image.height - size))
        box = (round(left), round(top), round(left + size), round(top + size))
        return _save(series_id, image.convert("RGB").crop(box))


def _save(series_id: str, image: Image.Image) -> str:
    series_store.load(series_id)  # it must exist
    name = f"face_{uuid.uuid4().hex[:8]}.jpg"
    image.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(
        series_store.folder_of(series_id) / name, quality=90
    )
    return name


def remove_unused(series_id: str) -> None:
    """Not the recent ones: undo in the series manager can still bring those back."""
    used = {c["face"] for c in series_store.knowledge(series_id)["characters"]}
    for file in series_store.folder_of(series_id).glob("face_*.jpg"):
        if file.name not in used and time.time() - file.stat().st_mtime > DAY:
            file.unlink(missing_ok=True)


def pack(series_id: str, names: list[str]) -> dict[str, str]:
    """The pictures as text, to go in a file with the rest of the series."""
    folder = series_store.folder_of(series_id)
    return {
        name: base64.b64encode((folder / name).read_bytes()).decode("ascii")
        for name in names
        if (folder / name).exists()
    }


def unpack(series_id: str, pictures: dict[str, str]) -> dict[str, str]:
    """Save pictures from a file. Returns their new names by the old ones; bad ones are left out."""
    names = {}
    for old, data in pictures.items():
        try:
            with Image.open(io.BytesIO(base64.b64decode(data, validate=True))) as image:
                if max(image.size) <= 4 * SIZE and image.width == image.height:
                    names[old] = _save(series_id, image.convert("RGB"))
        except (OSError, ValueError, binascii.Error, Image.DecompressionBombError):
            continue
    return names

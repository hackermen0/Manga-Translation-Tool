"""The fonts a user added. They are kept in the user's settings folder, never in the project."""

from __future__ import annotations

import hashlib
import io
import os
import re
from pathlib import Path

# pyrefly: ignore [missing-import]
from PIL import ImageFont

from translation import settings

LARGEST = 30 * 1024 * 1024
FONT_ID = re.compile(r"[0-9a-f]{24}\.(ttf|otf)")

# How a file names its thickness. The first that fits counts, so the longer names come first.
WEIGHTS = [
    ("extralight", 200), ("ultralight", 200), ("thin", 100), ("light", 300),
    ("semibold", 600), ("demi", 600), ("extrabold", 800), ("ultrabold", 800), ("bold", 700),
    ("medium", 500), ("black", 900), ("heavy", 900),
]


class NotAFont(ValueError):
    """The message is meant for the user."""


def folder() -> Path:
    return settings.settings_file().parent / "fonts"


def _describe(data: bytes) -> dict:
    """The family, weight and slant that a font file gives itself."""
    try:
        family, style = ImageFont.truetype(io.BytesIO(data), 20).getname()
    except (OSError, ValueError) as error:
        raise NotAFont("This file is damaged or isn't a font.") from error
    # The name ends up inside quotes in CSS
    family = " ".join(re.sub(r"[\"'\\\x00-\x1f]", " ", family or "").split())
    if not family:
        raise NotAFont("This font has no name, so it can't be listed.")
    words = re.sub(r"[^a-z]", "", (style or "").lower())
    return {
        "family": family,
        "weight": next((weight for name, weight in WEIGHTS if name in words), 400),
        "style": "italic" if "italic" in words or "oblique" in words else "normal",
    }


def add(data: bytes) -> dict:
    """Keeps a font. Adding the same file again changes nothing."""
    if data[:4] == b"PK\x03\x04":
        raise NotAFont("This is a zip file. Unzip it, then add the .ttf or .otf file inside.")
    if data[:4] in (b"\x00\x01\x00\x00", b"true"):
        extension = "ttf"
    elif data[:4] == b"OTTO":
        extension = "otf"
    else:
        raise NotAFont("Only .ttf and .otf fonts can be added.")
    font = _describe(data)
    font_id = f"{hashlib.sha256(data).hexdigest()[:24]}.{extension}"
    path = folder() / font_id
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_suffix(".tmp")
        draft.write_bytes(data)
        os.replace(draft, path)
    return {"id": font_id, **font}


def find(font_id: str) -> Path | None:
    path = folder() / font_id
    return path if FONT_ID.fullmatch(font_id) and path.is_file() else None


def list_all() -> list[dict]:
    fonts = []
    for path in folder().glob("*.?tf"):
        if not FONT_ID.fullmatch(path.name):
            continue
        try:
            fonts.append({"id": path.name, **_describe(path.read_bytes())})
        except (OSError, NotAFont):
            continue  # one bad file must not hide the others
    return sorted(fonts, key=lambda f: (f["family"].lower(), f["weight"], f["style"]))


def delete(font_id: str) -> bool:
    path = find(font_id)
    if path:
        path.unlink()
    return path is not None

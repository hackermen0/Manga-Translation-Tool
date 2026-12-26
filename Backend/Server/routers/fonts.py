"""Fonts that the user adds from their own files."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, File, HTTPException, UploadFile
# pyrefly: ignore [missing-import]
from fastapi.responses import FileResponse

from services import font_store

router = APIRouter(prefix="/api/fonts")


@router.get("")
def list_fonts():
    return {"fonts": font_store.list_all()}


@router.post("")
def add_font(file: UploadFile = File(...)):
    data = file.file.read(font_store.LARGEST + 1)
    if len(data) > font_store.LARGEST:
        raise HTTPException(status_code=400, detail="This file is larger than 30 MB.")
    try:
        return font_store.add(data)
    except font_store.NotAFont as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/{font_id}")
def get_font(font_id: str):
    path = font_store.find(font_id)
    if not path:
        raise HTTPException(status_code=404, detail="This font isn't there any more.")
    return FileResponse(path, media_type=f"font/{path.suffix[1:]}")


@router.delete("/{font_id}")
def delete_font(font_id: str):
    if not font_store.delete(font_id):
        raise HTTPException(status_code=404, detail="This font isn't there any more.")
    return {"deleted": font_id}

"""How far the download of the models is, and starting it."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter

from services import model_downloads

router = APIRouter(prefix="/api/models")


@router.get("")
def get_status():
    return model_downloads.status()


@router.post("/download")
def start_download():
    model_downloads.start()
    return model_downloads.status()

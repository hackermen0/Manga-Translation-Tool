"""Downloads missing models in the background, so the editor can show how far it is."""

import errno
import shutil
import threading
import urllib.error

import download_models

# What each group of files does, in the order they are needed for a page.
PARTS = {
    "Speech bubble finder": ["speech_bubble_detector.onnx"],
    "Japanese reader": ["manga_ocr_encoder.onnx", "manga_ocr_decoder.onnx", "manga_ocr_vocab.txt"],
    "Sound effect finder": ["text_detector.onnx"],
    "Artwork cleaner": ["letter_segmentation.onnx", "lama_manga_dynamic.onnx"],
}
SPARE_BYTES = 100_000_000  # left free on the drive

_lock = threading.Lock()
_worker: threading.Thread | None = None
_problem = ""
_downloaded: dict[str, int] = {}


def status() -> dict:
    """`state` is ready, downloading, failed or missing; sizes are in bytes."""
    parts = []
    for label, names in PARTS.items():
        total = sum(download_models.MODELS[name]["size"] for name in names)
        parts.append({"label": label, "done": sum(map(_bytes_done, names)), "total": total})
    if not _missing():
        state = "ready"
    elif _worker is not None and _worker.is_alive():
        state = "downloading"
    else:
        state = "failed" if _problem else "missing"
    return {"state": state, "problem": _problem if state == "failed" else "", "parts": parts}


def start() -> None:
    """Fetch whatever is missing. Does nothing if that is already going on."""
    global _worker, _problem
    with _lock:
        if (_worker is not None and _worker.is_alive()) or not _missing():
            return
        _problem = ""
        _worker = threading.Thread(target=_download_missing, daemon=True)
        _worker.start()


def _missing() -> list[str]:
    names = [name for part in PARTS.values() for name in part]
    return [name for name in names if not download_models.is_present(name)]


def _bytes_done(name: str) -> int:
    size = download_models.MODELS[name]["size"]
    return size if download_models.is_present(name) else min(_downloaded.get(name, 0), size)


def _download_missing() -> None:
    global _problem
    try:
        _check_space()
        for name in _missing():
            try:
                download_models.download(name, lambda done: _downloaded.update({name: done}))
            finally:
                _downloaded.pop(name, None)
    except Exception as error:
        print(f"Model download failed: {error!r}")
        _problem = _explain(error)


def _check_space() -> None:
    download_models.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(download_models.MODELS_DIR).free
    needed = sum(download_models.MODELS[name]["size"] for name in _missing()) + SPARE_BYTES
    if free < needed:
        raise OSError(errno.ENOSPC, "Not enough free space")


def _explain(error: Exception) -> str:
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return "There is not enough free space on this drive. Free some space, then try again."
    if isinstance(error, urllib.error.HTTPError):
        return f"The website with the models answered with an error ({error.code}). Try again later."
    if isinstance(error, PermissionError):
        return f"The models could not be saved in {download_models.MODELS_DIR}."
    if isinstance(error, ValueError):
        return "A file arrived incomplete or damaged. Try again."
    return "Check your internet connection, then try again."

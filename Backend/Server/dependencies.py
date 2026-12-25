"""Lazily constructed, process-wide model instances.

Heavy imports live inside the getters so the API can start (and be tested)
without ONNX Runtime or any model weights being present.
"""

import sys
from functools import lru_cache
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.append(str(backend_dir))

from config import (
    LAMA_WEIGHTS,
    LETTER_FINDER_WEIGHTS,
    MODELS_DIR,
    SPEECH_BUBBLE_DETECTOR_WEIGHTS,
    TEXT_DETECTOR_WEIGHTS,
)
from download_models import is_present


class ModelMissing(FileNotFoundError):
    """A model still has to be downloaded. The server answers by starting that (see main.py)."""


def _weights(path: Path) -> str:
    if not is_present(path.name):
        raise ModelMissing(
            f"Model weights not found at {path}. Run: python Backend/download_models.py"
        )
    return str(path)


@lru_cache(maxsize=None)
def get_bubble_detector():
    from speech_bubble_detection.detector import SpeechBubbleDetector

    return SpeechBubbleDetector(_weights(SPEECH_BUBBLE_DETECTOR_WEIGHTS))


@lru_cache(maxsize=None)
def get_text_detector():
    from yolo import Yolo

    return Yolo(_weights(TEXT_DETECTOR_WEIGHTS))


@lru_cache(maxsize=None)
def get_ocr_processor():
    from ocr.processor import READER_FILES, MangaOCRProcessor

    return MangaOCRProcessor([_weights(MODELS_DIR / name) for name in READER_FILES])


def get_manga_translator():
    """Made anew each time, so a changed key or model is used at once."""
    from translation import settings
    from translation.translate import MangaTranslationEngine

    chosen = settings.load()
    return MangaTranslationEngine(settings.active_key(), chosen.model, chosen.half_price)


@lru_cache(maxsize=None)
def get_lama_session():
    from onnx_session import open_model

    return open_model(_weights(LAMA_WEIGHTS))


def get_letter_finder():
    """The model that finds lettering, or None without its file: then rules find it."""
    return _open_letter_finder() if is_present(LETTER_FINDER_WEIGHTS.name) else None


@lru_cache(maxsize=None)
def _open_letter_finder():
    from inpainting.letter_model import LetterFinder
    from onnx_session import open_model

    return LetterFinder(open_model(str(LETTER_FINDER_WEIGHTS)))

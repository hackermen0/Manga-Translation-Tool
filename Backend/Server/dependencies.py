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
    MODELS_DIR,
    SPEECH_BUBBLE_DETECTOR_WEIGHTS,
    TEXT_DETECTOR_WEIGHTS,
)


def _weights(path: Path) -> str:
    """The model file, downloaded first if it is missing."""
    if not path.exists():
        from download_models import download

        download(path.name)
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

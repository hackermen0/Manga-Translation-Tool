"""Lazily constructed, process-wide model instances.

Heavy imports live inside the getters so the API can start (and be tested)
without torch, YOLO or any model weights being present.
"""

import sys
from functools import lru_cache
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.append(str(backend_dir))

from config import LAMA_WEIGHTS, SPEECH_BUBBLE_DETECTOR_WEIGHTS, TEXT_DETECTOR_WEIGHTS


def _require_weights(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(
            f"Model weights not found at {path}. Run: python Backend/download_models.py"
        )
    return str(path)


@lru_cache(maxsize=None)
def get_bubble_detector():
    from speech_bubble_detection.detector import SpeechBubbleDetector

    return SpeechBubbleDetector(_require_weights(SPEECH_BUBBLE_DETECTOR_WEIGHTS))


@lru_cache(maxsize=None)
def get_text_detector():
    from ultralytics import YOLO

    return YOLO(_require_weights(TEXT_DETECTOR_WEIGHTS), task="detect")


@lru_cache(maxsize=None)
def get_ocr_processor():
    from ocr.processor import MangaOCRProcessor

    return MangaOCRProcessor()


def get_manga_translator():
    """Made anew each time, so a changed key or model is used at once."""
    from translation import settings
    from translation.translate import MangaTranslationEngine

    chosen = settings.load()
    return MangaTranslationEngine(settings.active_key(), chosen.model, chosen.half_price)


@lru_cache(maxsize=None)
def get_lama_session():
    # torch is imported first so its bundled CUDA libraries are discoverable.
    import torch
    import onnxruntime as ort

    if not LAMA_WEIGHTS.exists():
        from download_models import download

        download("lama_manga_dynamic.onnx")

    providers = ["CPUExecutionProvider"]
    if torch.cuda.is_available():
        providers.insert(0, "CUDAExecutionProvider")
    print(f"Initializing LaMa InferenceSession with providers: {providers}")
    return ort.InferenceSession(str(LAMA_WEIGHTS), providers=providers)

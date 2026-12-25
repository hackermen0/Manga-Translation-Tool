import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR.parent

# The installed app keeps workspaces and models here, as it can't write beside its own code.
DATA_DIR = os.environ.get("BUBBLEWRIGHT_DATA_DIR")

WORKSPACES_DIR = Path(DATA_DIR or BASE_DIR) / "workspaces"
WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)

# Fetch missing weights with `python Backend/download_models.py`.
MODELS_DIR = Path(DATA_DIR or BACKEND_DIR) / "models"
SPEECH_BUBBLE_DETECTOR_WEIGHTS = MODELS_DIR / "speech_bubble_detector.onnx"
TEXT_DETECTOR_WEIGHTS = MODELS_DIR / "text_detector.onnx"
LAMA_WEIGHTS = MODELS_DIR / "lama_manga_dynamic.onnx"
LETTER_FINDER_WEIGHTS = MODELS_DIR / "letter_segmentation.onnx"

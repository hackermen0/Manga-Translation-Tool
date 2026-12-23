from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR.parent

WORKSPACES_DIR = BASE_DIR / "workspaces"
WORKSPACES_DIR.mkdir(exist_ok=True)

# Fetch missing weights with `python Backend/download_models.py`.
MODELS_DIR = BACKEND_DIR / "models"
SPEECH_BUBBLE_DETECTOR_WEIGHTS = MODELS_DIR / "speech_bubble_detector.pt"
TEXT_DETECTOR_WEIGHTS = MODELS_DIR / "text_detector.onnx"
LAMA_WEIGHTS = MODELS_DIR / "lama_manga_dynamic.onnx"

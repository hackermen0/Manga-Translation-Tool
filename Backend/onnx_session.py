"""Opening the ONNX models, which run without PyTorch."""

from pathlib import Path


def open_model(path: str | Path):
    # Imported on demand, so the tests don't need it.
    import onnxruntime as ort

    if not Path(path).exists():
        raise FileNotFoundError(
            f"Model weights not found at {path}. Run: python Backend/download_models.py"
        )
    # NVIDIA cards are only offered by the onnxruntime-gpu package.
    wanted = ("CUDAExecutionProvider", "CPUExecutionProvider")
    available = ort.get_available_providers()
    return ort.InferenceSession(str(path), providers=[p for p in wanted if p in available])

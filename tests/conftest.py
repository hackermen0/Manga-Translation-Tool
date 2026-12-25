import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

BACKEND = Path(__file__).resolve().parent.parent / "Backend"
sys.path[:0] = [str(BACKEND / "Server"), str(BACKEND)]

import config  # noqa: E402
import dependencies  # noqa: E402

WORKSPACE = "chapter_test"


@pytest.fixture(autouse=True)
def private_settings(tmp_path, monkeypatch):
    """Keep the tests away from the real API key and settings of whoever runs them."""
    from translation import settings

    monkeypatch.setenv("BUBBLEWRIGHT_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.delenv(settings.KEY_NAME, raising=False)
    monkeypatch.setattr(settings, "ENV_FOLDERS", [])


@pytest.fixture(autouse=True)
def no_letter_model(tmp_path, monkeypatch):
    """The same results whether or not the model that finds lettering is there."""
    monkeypatch.setattr(dependencies, "LETTER_FINDER_WEIGHTS", tmp_path / "missing.onnx")


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A one-page workspace on disk: white page, one bubble with text in it."""
    monkeypatch.setattr(config, "WORKSPACES_DIR", tmp_path)
    original = tmp_path / WORKSPACE / "original"
    original.mkdir(parents=True)

    page = np.full((200, 300, 3), 255, np.uint8)
    cv2.rectangle(page, (50, 50), (150, 150), (0, 0, 0), 2)
    cv2.putText(page, "A", (85, 115), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 3)
    cv2.imwrite(str(original / "page_01.png"), page)

    state = {
        "workspace_id": WORKSPACE,
        "name": "Test",
        "pages": [
            {
                "page_id": "page_01",
                "original_filename": "one.png",
                "original_url": f"/workspaces/{WORKSPACE}/original/page_01.png",
                "inpainted_url": None,
                "bubbles": [],
                "detected": False,
            }
        ],
    }
    path = tmp_path / WORKSPACE / "chapter_data.json"
    path.write_text(json.dumps(state), encoding="utf-8")
    return path


@pytest.fixture
def client(workspace):
    from fastapi.testclient import TestClient
    from main import app

    return TestClient(app, base_url="http://127.0.0.1:8000")


@pytest.fixture
def stub_model(monkeypatch):
    """Replace a model getter in `dependencies` with a lightweight stand-in."""

    def install(getter_name, instance):
        monkeypatch.setattr(dependencies, getter_name, lambda: instance)
        return instance

    return install


@pytest.fixture
def read_state(workspace):
    return lambda: json.loads(workspace.read_text(encoding="utf-8"))

"""Downloading missing models in the background, and what the editor hears about it."""

import hashlib
import threading

import dependencies
import download_models
import pytest
from services import model_downloads


@pytest.fixture
def models(tmp_path, monkeypatch):
    """Two small models that come from this computer. Neither has been downloaded yet."""
    entries = {}
    for name, content in {"finder.onnx": b"finder", "reader.onnx": b"reader model"}.items():
        (tmp_path / name).write_bytes(content)
        entries[name] = {
            "url": (tmp_path / name).as_uri(),
            "sha256": hashlib.sha256(content).hexdigest(),
            "size": len(content),
        }
    monkeypatch.setattr(download_models, "MODELS", entries)
    monkeypatch.setattr(download_models, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(model_downloads, "PARTS", {"Finder": ["finder.onnx"], "Reader": ["reader.onnx"]})
    monkeypatch.setattr(model_downloads, "SPARE_BYTES", 0)
    monkeypatch.setattr(model_downloads, "_worker", None)
    monkeypatch.setattr(model_downloads, "_problem", "")
    return entries


def finish():
    model_downloads._worker.join(timeout=10)


def test_every_model_belongs_to_a_part():
    names = [name for part in model_downloads.PARTS.values() for name in part]
    assert sorted(names) == sorted(download_models.MODELS)


def test_missing_models_are_downloaded(client, models):
    assert client.get("/api/models").json() == {
        "state": "missing",
        "problem": "",
        "parts": [{"label": "Finder", "done": 0, "total": 6}, {"label": "Reader", "done": 0, "total": 12}],
    }
    assert client.post("/api/models/download").status_code == 200
    finish()
    status = client.get("/api/models").json()
    assert status["state"] == "ready"
    assert [part["done"] for part in status["parts"]] == [6, 12]


def test_progress_is_reported_and_only_one_download_runs(client, models, monkeypatch):
    halfway, go_on, calls = threading.Event(), threading.Event(), []

    def slow(name, on_progress):
        calls.append(name)
        on_progress(3)
        halfway.set()
        assert go_on.wait(10)
        (download_models.MODELS_DIR / name).write_bytes(b"x" * models[name]["size"])

    monkeypatch.setattr(download_models, "download", slow)
    client.post("/api/models/download")
    assert halfway.wait(10)
    status = client.post("/api/models/download").json()
    assert status["state"] == "downloading"
    assert status["parts"][0]["done"] == 3
    go_on.set()
    finish()
    assert calls == ["finder.onnx", "reader.onnx"]


def test_a_failure_is_explained_and_can_be_tried_again(client, models):
    right, models["reader.onnx"]["sha256"] = models["reader.onnx"]["sha256"], "0" * 64
    client.post("/api/models/download")
    finish()
    status = client.get("/api/models").json()
    assert status["state"] == "failed" and "damaged" in status["problem"]
    assert [part["done"] for part in status["parts"]] == [6, 0]

    models["reader.onnx"]["sha256"] = right
    client.post("/api/models/download")
    finish()
    assert client.get("/api/models").json()["state"] == "ready"


def test_a_full_drive_is_noticed_before_downloading(client, models, monkeypatch):
    monkeypatch.setattr(model_downloads, "SPARE_BYTES", 10**18)
    client.post("/api/models/download")
    finish()
    assert "free space" in client.get("/api/models").json()["problem"]


@pytest.mark.parametrize("step", ["detect", "inpaint-sfx"])
def test_using_a_missing_model_starts_the_download(client, models, monkeypatch, step):
    started = []
    monkeypatch.setattr(model_downloads, "start", lambda: started.append(True))
    monkeypatch.setattr(dependencies, "is_present", lambda name: False)
    dependencies.get_bubble_detector.cache_clear()
    body = {"json": {"bubbles": []}} if step == "inpaint-sfx" else {}
    response = client.post(f"/api/workspace/chapter_test/page/1/{step}", **body)
    assert response.status_code == 503
    assert "still downloading" in response.json()["detail"]
    assert started == [True]

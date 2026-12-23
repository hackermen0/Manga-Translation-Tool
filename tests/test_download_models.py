import hashlib

import download_models
import pytest


@pytest.fixture
def model(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    source.write_bytes(b"weights")
    monkeypatch.setattr(download_models, "MODELS_DIR", tmp_path / "models")
    entry = {"url": source.as_uri(), "sha256": hashlib.sha256(b"weights").hexdigest()}
    monkeypatch.setattr(download_models, "MODELS", {"m.onnx": entry})
    return entry


def test_download_is_verified_and_moved_into_place(model):
    assert not download_models.is_valid("m.onnx")
    assert download_models.download("m.onnx").read_bytes() == b"weights"
    assert download_models.is_valid("m.onnx")


def test_bad_checksum_leaves_nothing_behind(model):
    model["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Checksum"):
        download_models.download("m.onnx")
    assert list(download_models.MODELS_DIR.iterdir()) == []

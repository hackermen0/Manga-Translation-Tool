import hashlib

import download_models
import pytest


@pytest.fixture
def model(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    source.write_bytes(b"weights")
    monkeypatch.setattr(download_models, "MODELS_DIR", tmp_path / "models")
    entry = {"url": source.as_uri(), "sha256": hashlib.sha256(b"weights").hexdigest(), "size": 7}
    monkeypatch.setattr(download_models, "MODELS", {"m.onnx": entry})
    return entry


def test_download_is_verified_and_moved_into_place(model):
    assert not download_models.is_valid("m.onnx")
    assert download_models.download("m.onnx").read_bytes() == b"weights"
    assert download_models.is_valid("m.onnx") and download_models.is_present("m.onnx")


def test_bad_checksum_leaves_nothing_behind(model):
    model["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Checksum"):
        download_models.download("m.onnx")
    assert list(download_models.MODELS_DIR.iterdir()) == []


def test_the_terminal_shows_percentages(model, monkeypatch, capsys):
    model["size"] = 2_000_000
    monkeypatch.setattr(download_models.sys.stdout, "isatty", lambda: True, raising=False)
    show = download_models.percentage("m.onnx")
    for done in (0, 1_000_000, 1_000_100, 2_000_000):
        show(done)
    lines = [line.strip() for line in capsys.readouterr().out.split("\r") if line]
    assert lines == ["0%  0 of 2 MB", "50%  1 of 2 MB", "100%  2 of 2 MB"]

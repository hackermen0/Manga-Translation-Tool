"""The code around the ONNX models, with stand-ins for the models themselves."""

import types

import numpy as np
import pytest
from PIL import Image

import desktop_setup
import download_models
import yolo
from ocr import reader


def test_the_page_is_fitted_with_an_even_border():
    page = np.zeros((300, 200, 3), np.uint8)
    padded, scale, (left, top) = yolo.fit_page(page, 640)
    assert scale == pytest.approx(640 / 300)
    assert padded.shape == (640, 448, 3)  # 427 wide, filled up to a multiple of 32
    assert (left, top) == (10, 0)
    assert (padded[:, :10] == 114).all() and (padded[:, 10:437] == 0).all()
    assert (padded[:, 437:] == 114).all()


def test_only_the_surest_of_overlapping_boxes_is_kept():
    boxes = np.array([[0, 0, 10, 10], [0, 0, 10, 11], [5, 0, 15, 10], [50, 50, 60, 60]], float)
    assert yolo.drop_repeats(boxes, np.array([0.5, 0.9, 0.4, 0.7])) == [1, 3, 2]
    assert yolo.drop_repeats(np.zeros((0, 4)), np.zeros(0)) == []


def fake_yolo(monkeypatch, *output):
    session = types.SimpleNamespace(
        get_inputs=lambda: [types.SimpleNamespace(name="images")],
        run=lambda names, inputs: list(output),
    )
    monkeypatch.setattr(yolo, "open_model", lambda path: session)
    return yolo.Yolo("model.onnx")


def test_boxes_and_masks_come_back_in_page_pixels(monkeypatch):
    # A 64 x 64 page, seen at 128 x 128. The model draws its shapes at a quarter of that.
    rows = np.array([[64, 64, 32, 64, 0.9, 1.0], [20, 20, 8, 8, 0.1, 1.0]], np.float32)
    model = fake_yolo(monkeypatch, rows.T[None], np.ones((1, 1, 32, 32), np.float32))
    found = model.find(np.zeros((64, 64, 3), np.uint8), size=128, conf=0.2)
    assert found.boxes.tolist() == [[24, 16, 40, 48]]
    assert found.scores.tolist() == pytest.approx([0.9])
    ys, xs = np.nonzero(found.masks[0])
    assert found.masks[0].shape == (128, 128)
    assert abs(xs.min() - 48) <= 2 and abs(xs.max() - 79) <= 2
    assert abs(ys.min() - 32) <= 2 and abs(ys.max() - 95) <= 2


def test_a_page_with_nothing_on_it(monkeypatch):
    model = fake_yolo(monkeypatch, np.zeros((1, 6, 5), np.float32), np.ones((1, 1, 32, 32), np.float32))
    found = model.find(np.zeros((64, 64, 3), np.uint8), size=128, conf=0.2)
    assert len(found.boxes) == len(found.scores) == len(found.masks) == 0


class FakeWriter:
    """Always wants to write the letters of `text` next, then stop."""

    def __init__(self, text, letters=12):
        self.text, self.letters = text, letters

    def run(self, names, inputs):
        step, texts = int(inputs["position"][0, 0]), len(inputs["letters"])
        logits = np.zeros((texts, self.letters), np.float32)
        logits[:, self.text[step] if step < len(self.text) else reader.END] = 9
        assert inputs["past_key0"].shape == (texts, 12, step, 64)
        grown = np.zeros((texts, 12, step + 1, 64), np.float32)
        return [logits, *[grown] * 4]


def fake_reader(monkeypatch, tmp_path, text):
    vocabulary = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", *"あいうA…", "##え", ""]
    file = tmp_path / "vocab.txt"
    file.write_text("\n".join(vocabulary), encoding="utf-8")
    looker = types.SimpleNamespace(run=lambda names, inputs: [], get_outputs=lambda: [])
    models = {"looker": looker, "writer": FakeWriter(text)}
    monkeypatch.setattr(reader, "open_model", models.get)
    return reader.JapaneseReader("looker", "writer", file)


def test_letters_are_written_until_the_end_mark(monkeypatch, tmp_path):
    read = fake_reader(monkeypatch, tmp_path, [5, 6, 10, 8, 9])
    assert read(Image.new("RGB", (30, 60), "white")) == "あいえＡ．．．"


def test_the_same_three_letters_are_not_written_twice():
    assert reader.after_repeat([2, 5, 6, 7, 5, 6]) == [7]
    assert reader.after_repeat([2, 5]) == []


def test_reading_stops_even_if_the_model_never_does(monkeypatch, tmp_path):
    monkeypatch.setattr(reader, "MOST_LETTERS", 20)
    read = fake_reader(monkeypatch, tmp_path, [5, 6, 7, 8] * 10)
    assert 0 < len(read(Image.new("L", (10, 10)))) <= 60


def test_the_installer_fetches_every_model():
    assert desktop_setup.SIZES.keys() == download_models.MODELS.keys()

"""The page workflow through the HTTP API, with the models stubbed out."""

import cv2
import numpy as np

from inpainting.cleaner import HybridMangaCleaner

URL = "/api/workspace/chapter_test"
SQUARE = [{"x": x, "y": y} for x, y in [(50.0, 50.0), (150.0, 50.0), (150.0, 150.0), (50.0, 150.0)]]


class FakeDetector:
    def process_page(self, image_path, conf):
        return {"bubbles": [{"bubble_id": 1, "points": SQUARE}]}


class FakeOCR:
    def extract_page_texts(self, image_path, bubbles):
        return [{"bubble_id": b["id"], "original_text": "竜児"} for b in bubbles]


class FakeTranslator:
    def translate_page_bubbles(self, bubbles, glossary=None):
        self.bubbles, self.glossary = bubbles, glossary
        return [{"bubble_id": b["bubble_id"], "en_text": "Ryuuji"} for b in bubbles]


def test_detect_ocr_translate_and_clean(client, stub_model, read_state, workspace):
    stub_model("get_bubble_detector", FakeDetector())
    stub_model("get_ocr_processor", FakeOCR())
    stub_model("get_manga_cleaner", HybridMangaCleaner())
    translator = stub_model("get_manga_translator", FakeTranslator())
    entry = {"source": "竜児", "target": "Ryuuji"}
    assert client.put(f"{URL}/glossary", json={"glossary": [entry]}).status_code == 200

    for step in ("detect", "ocr", "translate"):
        assert client.post(f"{URL}/page/1/{step}").status_code == 200
    assert translator.glossary == [entry]
    assert translator.bubbles[0]["bbox"] == {"x1": 50, "y1": 50, "x2": 150, "y2": 150}

    bubbles = read_state()["pages"][0]["bubbles"]
    assert (bubbles[0]["ja_text"], bubbles[0]["en_text"]) == ("竜児", "Ryuuji")

    response = client.post(f"{URL}/page/1/inpaint", json={"bubbles": bubbles})
    assert response.status_code == 200
    cleaned = cv2.imread(str(workspace.parent / "inpainted" / "page_01_inpainted.png"))
    assert (cleaned[80:120, 80:120] == 255).all()  # lettering gone
    assert (cleaned[50, 60:140] == 0).all()  # bubble outline kept


def test_steps_must_run_in_order(client):
    assert client.post(f"{URL}/page/1/ocr").status_code == 400
    assert client.post(f"{URL}/page/1/translate").status_code == 400
    assert client.post(f"{URL}/page/1/inpaint", json={"bubbles": []}).status_code == 400


def test_unknown_workspace_and_page(client):
    assert client.post("/api/workspace/nope/page/1/detect").status_code == 404
    assert client.post(f"{URL}/page/9/detect").status_code == 404


def test_healing_strokes_round_trip(client, read_state):
    stroke = {
        "points": [{"x": 5, "y": 6}],
        "brushSize": 20,
        "type": "heal",
        "hardness": 0.5,
        "sourceMode": "manual",
        "sourceAnchor": {"x": 40, "y": 50},
    }
    assert client.put(f"{URL}/page/1/strokes", json={"strokes": [stroke]}).status_code == 200
    saved = read_state()["pages"][0]["redrawingStrokes"][0]
    assert {key: saved[key] for key in stroke} == stroke


def test_glossary_is_per_workspace_and_rejects_blank_terms(client, read_state):
    blank = {"glossary": [{"source": "", "target": "x"}]}
    assert client.put(f"{URL}/glossary", json=blank).status_code == 422
    assert "glossary" not in read_state()
    assert client.put("/api/workspace/nope/glossary", json={"glossary": []}).status_code == 404


def test_base64_falls_back_to_the_original(client):
    original = client.get(f"{URL}/page/1/original-base64").json()["base64"]
    assert client.get(f"{URL}/page/1/inpainted-base64").json()["base64"] == original

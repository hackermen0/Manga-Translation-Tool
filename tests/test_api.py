"""The page workflow through the HTTP API, with the models stubbed out."""

import json
import shutil

import cv2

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


def test_translator_is_told_which_entries_are_sound_effects(client, stub_model, workspace):
    add_sound_effect(workspace)
    state = json.loads(workspace.read_text(encoding="utf-8"))
    state["pages"][0]["bubbles"] = [{**b, "ja_text": "ビクッ"} for b in LETTERING["bubbles"]]
    workspace.write_text(json.dumps(state), encoding="utf-8")
    translator = stub_model("get_manga_translator", FakeTranslator())
    assert client.post(f"{URL}/page/1/translate").status_code == 200
    assert [b["is_sfx"] for b in translator.bubbles] == [False, True]


SFX = [{"x": x, "y": y} for x, y in [(190.0, 50.0), (280.0, 50.0), (280.0, 150.0), (190.0, 150.0)]]
LETTERING = {
    "bubbles": [{"id": 1, "points": SQUARE}, {"id": 2, "points": SFX, "is_sfx": True}],
    "border_erosion": 2,
}


def add_sound_effect(workspace):
    """Letter the page's empty side, and mark its bubbles as detected."""
    path = str(workspace.parent / "original" / "page_01.png")
    page = cv2.imread(path)
    cv2.putText(page, "B", (215, 115), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 6)
    cv2.imwrite(path, page)
    state = json.loads(workspace.read_text(encoding="utf-8"))
    state["pages"][0]["detected"] = True
    workspace.write_text(json.dumps(state), encoding="utf-8")


def test_cleaning_steps_add_up_in_any_order(client, workspace, read_state):
    add_sound_effect(workspace)
    path = workspace.parent / "inpainted" / "page_01_inpainted.png"
    results = []
    for order in (("inpaint", "inpaint-sfx"), ("inpaint-sfx", "inpaint", "inpaint")):
        for step in order:
            assert client.post(f"{URL}/page/1/{step}", json=LETTERING).status_code == 200
            if len(results) == 0 and step == "inpaint":
                assert (cv2.imread(str(path))[80:120, 215:245] < 50).any()  # not asked for yet
        results.append(path.read_bytes())
        assert read_state()["pages"][0]["cleaned"] == {"bubbles": True, "sfx": True}
        state = read_state()
        state["pages"][0].update(cleaned=None, inpainted_url=None)
        workspace.write_text(json.dumps(state), encoding="utf-8")
        path.unlink()
    assert results[0] == results[1]


def test_pages_cleaned_before_steps_were_recorded_keep_clean_bubbles(client, workspace, read_state):
    add_sound_effect(workspace)
    state = read_state()
    state["pages"][0]["inpainted_url"] = "/workspaces/chapter_test/inpainted/page_01_inpainted.png"
    workspace.write_text(json.dumps(state), encoding="utf-8")
    assert client.post(f"{URL}/page/1/inpaint-sfx", json=LETTERING).status_code == 200
    cleaned = cv2.imread(str(workspace.parent / "inpainted" / "page_01_inpainted.png"))
    assert (cleaned[80:120, 80:120] == 255).all()


def test_cleaning_sfx_finds_them_first_and_keeps_the_text_of_bubbles(
    client, workspace, read_state, monkeypatch
):
    add_sound_effect(workspace)
    from routers import inpainting

    searches = []

    def find(image_path, known):
        searches.append(known)
        return [SFX]

    monkeypatch.setattr(inpainting, "find_page_sfx", find)
    bubble = {"id": 4, "points": SQUARE, "ja_text": "竜児", "en_text": "Ryuuji"}
    response = client.post(f"{URL}/page/1/inpaint-sfx", json={"bubbles": [bubble]})
    assert response.status_code == 200
    cleaned = cv2.imread(str(workspace.parent / "inpainted" / "page_01_inpainted.png"))
    assert (cleaned[70:125, 205:260] == 255).all()

    bubbles = read_state()["pages"][0]["bubbles"]
    assert [(b["id"], b["en_text"], b["is_sfx"]) for b in bubbles] == [
        (4, "Ryuuji", False),
        (5, "", True),
    ]
    assert response.json()["found_sfx"] == bubbles[1:]

    # Ones already marked are used as they are.
    again = client.post(f"{URL}/page/1/inpaint-sfx", json={"bubbles": bubbles})
    assert again.json()["found_sfx"] == [] and len(searches) == 1
    assert len(read_state()["pages"][0]["bubbles"]) == 2


def test_a_sound_effect_drawn_by_hand_does_not_hide_the_others(
    client, stub_model, workspace, read_state, monkeypatch
):
    from routers import inpainting

    add_sound_effect(workspace)
    stub_model("get_bubble_detector", FakeDetector())
    bubbles = client.post(f"{URL}/page/1/detect").json()["bubbles"]
    corner = [{"x": x, "y": y} for x, y in [(5.0, 5.0), (30.0, 5.0), (30.0, 30.0)]]
    bubbles.append({"id": 2, "points": corner, "is_sfx": True})
    client.put(f"{URL}/page/1/bubbles", json={"bubbles": bubbles})

    monkeypatch.setattr(inpainting, "find_page_sfx", lambda image_path, known: [SFX])
    found = [
        client.post(f"{URL}/page/1/inpaint-sfx", json={"bubbles": b}).json()["found_sfx"]
        for b in (bubbles, bubbles)
    ]
    assert [len(f) for f in found] == [1, 0]  # looked for once


def test_cleaning_a_page_keeps_edits_made_meanwhile(client, workspace, read_state, monkeypatch):
    add_sound_effect(workspace)
    originals = workspace.parent / "original"
    shutil.copy(originals / "page_01.png", originals / "page_02.png")
    state = read_state()
    second = {**state["pages"][0], "page_id": "page_02"}
    second["original_url"] = "/workspaces/chapter_test/original/page_02.png"
    state["pages"].append(second)
    workspace.write_text(json.dumps(state), encoding="utf-8")
    before = (originals / "page_02.png").read_bytes()

    from routers import inpainting

    def erase_while_editing(*args, **kwargs):
        edited = read_state()
        edited["pages"][1]["bubbles"] = [{"id": 9}]
        edited["pages"][0]["redrawingStrokes"] = [{"id": 3}]
        workspace.write_text(json.dumps(edited), encoding="utf-8")
        return erase_page(*args, **kwargs)

    erase_page = inpainting.erase_page
    monkeypatch.setattr(inpainting, "erase_page", erase_while_editing)
    assert client.post(f"{URL}/page/1/inpaint", json=LETTERING).status_code == 200

    first, other = read_state()["pages"]
    assert first["redrawingStrokes"] == [{"id": 3}] and first["inpainted_url"]
    assert other["bubbles"] == [{"id": 9}] and other["inpainted_url"] is None
    assert (originals / "page_02.png").read_bytes() == before
    assert [f.name for f in (workspace.parent / "inpainted").iterdir()] == ["page_01_inpainted.png"]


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


def test_list_workspaces_includes_the_cover_page(client, workspace, monkeypatch):
    monkeypatch.setattr("routers.workspace.WORKSPACES_DIR", workspace.parent.parent)
    empty = workspace.parent.parent / "chapter_empty"
    empty.mkdir()
    (empty / "chapter_data.json").write_text('{"name": "Empty", "pages": []}', encoding="utf-8")

    listed = {ws["name"]: ws for ws in client.get("/api/workspace").json()["workspaces"]}
    assert listed["Test"]["cover_url"] == "/workspaces/chapter_test/original/page_01.png"
    assert listed["Empty"]["cover_url"] is None

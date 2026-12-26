"""The page workflow through the HTTP API, with the models stubbed out."""

import asyncio
import json
import shutil
import threading

import cv2
import numpy as np
import pytest

URL = "/api/workspace/chapter_test"
SQUARE = [{"x": x, "y": y} for x, y in [(50.0, 50.0), (150.0, 50.0), (150.0, 150.0), (50.0, 150.0)]]


class FakeDetector:
    def process_page(self, image_path, conf):
        mask = np.zeros((200, 300), np.uint8)
        return {"bubbles": [{"bubble_id": 1, "points": SQUARE, "mask": mask}]}


class FakeOCR:
    def extract_page_texts(self, image_path, bubbles):
        return [{"bubble_id": b["id"], "original_text": "竜児"} for b in bubbles]


class FakeTranslator:
    """Remembers what it was asked, and calls everything Ryuuji."""

    def __init__(self):
        self.requests = []

    def translate_page(self, entries, glossary=None, image_path=None, context=None, careful=False,
                       patience=None, background=None):
        self.requests.append(
            {"entries": entries, "glossary": glossary, "image_path": image_path, "careful": careful,
             "background": background}
        )
        return {e["id"]: "Ryuuji" for e in entries}, {
            "tokens": 10, "dollars": 0.001, "half_price": True
        }


@pytest.fixture
def translator(stub_model):
    stub_model("get_bubble_detector", FakeDetector())
    stub_model("get_ocr_processor", FakeOCR())
    return stub_model("get_manga_translator", FakeTranslator())


def prepare(client, *steps):
    for step in steps or ("detect", "ocr"):
        assert client.post(f"{URL}/page/1/{step}").status_code == 200


def test_detect_ocr_translate_and_clean(client, translator, read_state, workspace):
    entry = {"source": "竜児", "target": "Ryuuji", "note": ""}
    series_url = f"/api/series/{client.get(URL).json()['workspace']['series_id']}/knowledge"
    assert client.put(series_url, json={"terms": [entry]}).status_code == 200

    for step in ("detect", "ocr", "translate"):
        assert client.post(f"{URL}/page/1/{step}").status_code == 200
    assert translator.requests[0]["glossary"] == [entry]
    assert translator.requests[0]["entries"][0]["points"] == SQUARE

    bubbles = read_state()["pages"][0]["bubbles"]
    assert (bubbles[0]["ja_text"], bubbles[0]["en_text"]) == ("竜児", "Ryuuji")

    response = client.post(f"{URL}/page/1/inpaint", json={"bubbles": bubbles})
    assert response.status_code == 200
    cleaned = cv2.imread(str(workspace.parent / "inpainted" / "page_01_inpainted.png"))
    assert (cleaned[80:120, 80:120] == 255).all()  # lettering gone
    assert (cleaned[50, 60:140] == 0).all()  # bubble outline kept


def test_the_preview_shows_what_would_be_sent_and_sends_nothing(client, translator):
    url = f"{URL}/page/1/translate/preview"
    assert client.get(url).json() == {"request": None}  # nothing on the page yet
    prepare(client)
    seen = client.get(url).json()
    assert "竜児" in seen["request"]["text"]
    assert (seen["texts"], seen["is_finished"], seen["model"]) == (1, False, "Gemini Helium")
    assert 0 < seen["dollars"] < 0.01
    assert not translator.requests
    client.post(f"{URL}/page/1/translate")
    assert client.get(url).json()["is_finished"] is True
    assert len(translator.requests) == 1


def test_a_failed_translation_reaches_the_user_and_changes_nothing(
    client, translator, read_state, monkeypatch
):
    def fail(*args, **kwargs):
        raise RuntimeError("Gemini is overloaded right now.")

    monkeypatch.setattr(translator, "translate_page", fail)
    prepare(client)
    before = read_state()["pages"]
    response = client.post(f"{URL}/page/1/translate")
    assert response.status_code == 500
    assert response.json()["detail"] == "Gemini is overloaded right now."
    assert read_state()["pages"] == before


def test_nothing_is_paid_for_twice(client, translator):
    prepare(client, "detect", "ocr", "translate")
    assert len(translator.requests) == 1

    # Translating, reading or detecting the page again needs no new request.
    reply = client.post(f"{URL}/page/1/translate").json()
    assert (reply["translated"], reply["already"], reply["spent"]) == (0, 1, None)
    prepare(client, "ocr", "translate")
    prepare(client, "detect", "ocr", "translate")
    assert len(translator.requests) == 1

    # Unless it is asked for.
    for body in ({"again": True}, {"bubble_id": 1}):
        assert client.post(f"{URL}/page/1/translate", json=body).json()["translated"] == 1
    assert [r["careful"] for r in translator.requests] == [False, False, True]


def test_a_bubble_added_later_is_read_and_translated_alone(client, translator, read_state):
    prepare(client, "detect", "ocr", "translate")
    first = read_state()["pages"][0]["bubbles"][0]
    first |= {"ja_text": "corrected", "en_text": "By hand"}
    moved = [{"x": p["x"], "y": p["y"] + 60} for p in SQUARE]
    added = [{"id": i, "points": moved, "ja_text": "", "en_text": ""} for i in (2, 3)]
    typed = {"id": 4, "points": moved, "ja_text": "", "en_text": "Typed"}
    client.put(f"{URL}/page/1/bubbles", json={"bubbles": [first, *added, typed]})

    # One of the new ones first, then whatever is left.
    texts = lambda reply: [(b["ja_text"], b["en_text"]) for b in reply.json()["bubbles"]]
    only = {"bubble_id": 2}
    read = client.post(f"{URL}/page/1/ocr", json=only)
    assert texts(read) == [("corrected", "By hand"), ("竜児", ""), ("", ""), ("", "Typed")]
    client.post(f"{URL}/page/1/translate", json=only)
    prepare(client, "ocr")
    done = client.post(f"{URL}/page/1/translate")
    assert (texts(done)[0], texts(done)[3]) == (("corrected", "By hand"), ("", "Typed"))
    assert all(english for _, english in texts(done))
    sent = [[e["id"] for e in r["entries"]] for r in translator.requests[1:]]
    assert sent[0] == [2] and 1 not in sum(sent, [])
    assert not any(r["careful"] for r in translator.requests)

    # Reading everything again is possible, but has to be asked for.
    again = client.post(f"{URL}/page/1/ocr", json={"again": True})
    assert texts(again)[0] == ("竜児", "By hand")


def box(x, y, width, height):
    return [{"x": a, "y": b} for a, b in
            [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]]


def test_detecting_again_keeps_the_users_work_and_only_adds(client, stub_model, read_state):
    found = [box(10, 10, 60, 60), box(100, 10, 60, 60), box(200, 10, 60, 60)]

    class Detector:
        def process_page(self, image_path, conf):
            mask = np.zeros((200, 300), np.uint8)
            return {"bubbles": [{"points": p, "mask": mask} for p in found]}

    stub_model("get_bubble_detector", Detector())
    first, second, third = client.post(f"{URL}/page/1/detect").json()["bubbles"]
    # One is made smaller and lettered, one deleted, one cut in two, and one drawn by hand.
    first |= {"points": box(20, 20, 30, 30), "ja_text": "竜児", "en_text": "Mine"}
    third["points"] = box(200, 10, 30, 60)
    half = {"id": 7, "points": box(230, 10, 30, 60), "is_sfx": True}
    drawn = {"id": 8, "points": box(10, 120, 40, 40), "is_sfx": True}
    mine = {"bubbles": [first, third, half, drawn], "deleted": second["points"]}
    client.put(f"{URL}/page/1/bubbles", json=mine)
    before = read_state()["pages"][0]["bubbles"]
    assert client.post(f"{URL}/page/1/detect").json()["added"] == []
    assert read_state()["pages"][0]["bubbles"] == before

    # A bubble that was missed is added next to them.
    found.append(box(150, 110, 60, 60))
    reply = client.post(f"{URL}/page/1/detect").json()
    assert reply["added"] == [9] and reply["bubbles"][:4] == before

    # Starting over is possible too, and brings the deleted one back.
    reply = client.post(f"{URL}/page/1/detect-reset").json()
    assert [b["points"] for b in reply["bubbles"]] == found
    assert not any(b["en_text"] or b["is_sfx"] for b in reply["bubbles"])
    assert client.post(f"{URL}/page/1/detect").json()["added"] == []

    # And if that is undone, the deleted one stays deleted.
    client.put(f"{URL}/page/1/bubbles", json={"bubbles": before})
    assert client.post(f"{URL}/page/1/detect").json()["added"] == [9]


def test_usage_lists_only_translations_that_cost_something(client, translator):
    prepare(client, "detect", "ocr", "translate", "translate")
    listed = client.get("/api/settings/translation/usage").json()["recent"]
    assert len(listed) == 1
    assert (listed[0]["texts"], listed[0]["skipped"], listed[0]["tokens"]) == (1, 0, 10)
    assert listed[0]["chapter"] and listed[0]["page"] and listed[0]["at"]


def test_a_translation_survives_when_usage_cannot_be_saved(
    client, translator, read_state, monkeypatch, tmp_path
):
    from translation import usage

    (tmp_path / "a_file").write_text("")
    monkeypatch.setattr(usage, "_file", lambda: tmp_path / "a_file" / "usage.json")
    prepare(client, "detect", "ocr", "translate")
    assert read_state()["pages"][0]["bubbles"][0]["en_text"] == "Ryuuji"


def test_a_slow_translation_can_be_waited_for_without_paying_again(client, translator, monkeypatch):
    from services import translation_jobs

    may_finish = threading.Event()
    answer = translator.translate_page

    def slowly(*args, **kwargs):
        assert may_finish.wait(10)
        return answer(*args, **kwargs)

    monkeypatch.setattr(translator, "translate_page", slowly)
    monkeypatch.setattr(translation_jobs, "WAIT_SECONDS", 0.05)
    prepare(client)
    for _ in range(3):  # as if the button was pressed again
        reply = client.post(f"{URL}/page/1/translate").json()
        assert reply == {"status": "working", "seconds": 0, "half_price": False}
    may_finish.set()
    monkeypatch.setattr(translation_jobs, "WAIT_SECONDS", 10)
    reply = client.get(f"{URL}/page/1/translate").json()
    assert reply["bubbles"][0]["en_text"] == "Ryuuji"
    assert len(translator.requests) == 1
    assert client.get(f"{URL}/page/1/translate").status_code == 404


@pytest.mark.parametrize("full_price", [True, False])
def test_waiting_for_half_price_can_be_ended(client, translator, monkeypatch, full_price):
    from services import translation_jobs
    from translation.patience import FullPriceWanted

    answer = translator.translate_page

    def half_price(*args, patience, **kwargs):
        patience.half_price = True
        try:
            asyncio.run(patience.wait(lambda: asyncio.sleep(10), 10))
        except FullPriceWanted:
            return answer(*args, **kwargs)

    monkeypatch.setattr(translator, "translate_page", half_price)
    monkeypatch.setattr(translation_jobs, "WAIT_SECONDS", 0.05)
    prepare(client)
    assert client.post(f"{URL}/page/1/translate").json()["half_price"] is True
    monkeypatch.setattr(translation_jobs, "WAIT_SECONDS", 5)
    if full_price:
        assert client.post(f"{URL}/page/1/translate/full-price").status_code == 200
        assert client.get(f"{URL}/page/1/translate").json()["translated"] == 1
    else:
        assert client.delete(f"{URL}/page/1/translate").status_code == 200
        assert client.get(f"{URL}/page/1/translate").json() == {"status": "stopped"}
        # Stopping what has ended already is no problem.
        assert client.delete(f"{URL}/page/1/translate").status_code == 200


def test_edits_made_while_translating_are_kept(client, translator, read_state, monkeypatch):
    answer = translator.translate_page
    other = [{"x": p["x"] + 120, "y": p["y"]} for p in SQUARE]

    def edit_meanwhile(entries, **kwargs):
        edited = [
            {"id": 1, "points": SQUARE, "ja_text": "竜児"},
            {"id": 2, "points": other, "ja_text": "新", "en_text": "typed by hand"},
        ]
        assert client.put(f"{URL}/page/1/bubbles", json={"bubbles": edited}).status_code == 200
        return answer(entries + [{"id": 2}], **kwargs)

    monkeypatch.setattr(translator, "translate_page", edit_meanwhile)
    prepare(client, "detect", "ocr", "translate")
    bubbles = read_state()["pages"][0]["bubbles"]
    assert [b["en_text"] for b in bubbles] == ["Ryuuji", "typed by hand"]


def test_the_page_image_is_sent_only_when_allowed(client, translator, workspace):
    prepare(client, "detect", "ocr", "translate")
    choice = {"model": "gemini-helium", "send_image": True}
    assert client.put("/api/settings/translation", json=choice).status_code == 200
    client.post(f"{URL}/page/1/translate", json={"again": True})
    original = workspace.parent / "original" / "page_01.png"
    assert [r["image_path"] for r in translator.requests] == [None, original]
    listed = client.get("/api/settings/translation/usage").json()["recent"]
    assert [entry["image"] for entry in listed] == [True, False]  # newest first


def test_translator_is_told_which_entries_are_sound_effects(client, translator, workspace):
    add_sound_effect(workspace)
    state = json.loads(workspace.read_text(encoding="utf-8"))
    state["pages"][0]["bubbles"] = [{**b, "ja_text": "ビクッ"} for b in LETTERING["bubbles"]]
    workspace.write_text(json.dumps(state), encoding="utf-8")
    assert client.post(f"{URL}/page/1/translate").status_code == 200
    sent = translator.requests[0]["entries"]
    assert [(b["id"], bool(b.get("is_sfx"))) for b in sent] == [(2, True), (1, False)]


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

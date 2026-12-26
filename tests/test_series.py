import base64
import io
import json
import os
from pathlib import Path

import pytest
from PIL import Image

from services import series_faces, series_store

PNG = ("p.png", b"not looked at", "image/png")


@pytest.fixture
def chapters(client, workspace):
    """Adds chapters from before there were series, next to the one named Test."""

    def add(name, **more):
        folder = workspace.parent.parent / f"chapter_{name.replace(' ', '')}"
        folder.mkdir()
        state = {"workspace_id": folder.name, "name": name, "pages": [], **more}
        (folder / "chapter_data.json").write_text(json.dumps(state), encoding="utf-8")
        return folder.name

    return add


def listed(client):
    return {s["name"]: s for s in client.get("/api/series").json()["series"]}


def known(client, name="Test"):
    url = f"/api/series/{listed(client)[name]['series_id']}"
    return url, client.get(f"{url}/knowledge").json()


def names(series):
    return [c["name"] for c in series["chapters"]]


def test_older_chapters_get_a_series_and_keep_everything(client, chapters, workspace, read_state):
    terms = [{"source": "竜児", "target": "Ryuuji"}]
    old = chapters("Random 3", glossary=terms)
    before = read_state()
    os.utime(workspace, (1000, 1000))

    series = listed(client)
    assert {name: names(s) for name, s in series.items()} == {
        "Test": ["Test"], "Random 3": ["Random 3"]
    }
    assert known(client, "Random 3")[1]["terms"] == [{**terms[0], "note": ""}]
    after = read_state()
    assert after.pop("series_id") == series["Test"]["series_id"]
    assert after == before
    assert workspace.stat().st_mtime == 1000  # still in its place among the recent ones
    assert listed(client).keys() == series.keys()  # looking again adds nothing


def test_chapters_move_to_another_series(client, chapters):
    other = chapters("Chapter 2")
    series_id = listed(client)["Test"]["series_id"]
    assert client.patch(f"/api/workspace/{other}", json={"series_id": series_id}).status_code == 200
    assert names(listed(client)["Test"]) == ["Chapter 2", "Test"]
    assert "Chapter 2" not in listed(client)  # its own series had nothing in it
    assert client.get(f"/api/workspace/{other}").json()["workspace"]["series_name"] == "Test"


def test_a_series_that_knows_something_stays_when_its_chapter_leaves(client, chapters):
    other = chapters("Chapter 2", glossary=[{"source": "a", "target": "b"}])
    series = listed(client)
    client.patch(f"/api/workspace/{other}", json={"series_id": series["Test"]["series_id"]})
    left = listed(client)["Chapter 2"]
    assert left["chapters"] == []
    assert client.delete(f"/api/series/{left['series_id']}").status_code == 200
    assert "Chapter 2" not in listed(client)


def test_deleting_a_series_takes_only_its_own_chapters(client, chapters, workspace):
    other, kept = chapters("Chapter 2"), chapters("Kept")
    series_id = listed(client)["Test"]["series_id"]
    client.patch(f"/api/workspace/{other}", json={"series_id": series_id})
    assert client.delete(f"/api/series/{series_id}?chapters=2").status_code == 200
    assert list(listed(client)) == ["Kept"]
    root = workspace.parent.parent
    left = {path.name for path in root.iterdir() if path.name.startswith(("chapter_", "deleted"))}
    assert left == {kept}
    assert client.delete(f"/api/series/{series_id}?chapters=2").status_code == 404


@pytest.mark.parametrize("agreed", ["", "?chapters=0", "?chapters=2"])
def test_a_series_is_kept_if_its_chapters_are_not_as_agreed(client, workspace, agreed):
    series_id = listed(client)["Test"]["series_id"]
    assert client.delete(f"/api/series/{series_id}{agreed}").status_code == 409
    assert names(listed(client)["Test"]) == ["Test"]
    assert (workspace.parent / "original" / "page_01.png").exists()


def test_nothing_is_deleted_if_a_file_is_in_use(client, workspace, monkeypatch):
    series_id = listed(client)["Test"]["series_id"]
    rename = Path.rename

    def in_use(path, target):
        if path.name == series_id:  # comes after its chapter
            raise PermissionError("in use")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", in_use)
    response = client.delete(f"/api/series/{series_id}?chapters=1")
    assert response.status_code == 409 and "in use" in response.json()["detail"]
    assert names(listed(client)["Test"]) == ["Test"]
    assert (workspace.parent / "original" / "page_01.png").exists()


def test_deleting_a_chapter_keeps_its_series_and_the_others(client, chapters, workspace):
    other = chapters("Chapter 2")
    series_id = listed(client)["Test"]["series_id"]
    client.patch(f"/api/workspace/{other}", json={"series_id": series_id})
    assert client.delete("/api/workspace/chapter_test").status_code == 200
    assert not workspace.parent.exists()
    assert names(listed(client)["Test"]) == ["Chapter 2"]
    assert client.delete(f"/api/workspace/{other}").status_code == 200
    assert names(listed(client)["Test"]) == []


@pytest.mark.parametrize("workspace_id", ["chapter_none", "series", "..%5Cchapter_test", "deleted"])
def test_only_chapters_can_be_deleted_as_one(client, workspace_id):
    before = listed(client)
    assert client.delete(f"/api/workspace/{workspace_id}").status_code == 404
    assert listed(client) == before


def test_a_series_is_made_first_and_gets_its_chapters_later(client):
    new = client.post("/api/series", json={"name": " Toradora ", "language": "ko"})
    series = listed(client)["Toradora"]
    assert series["series_id"] == new.json()["series"]["series_id"]
    assert (series["language"], series["chapters"]) == ("ko", [])
    assert client.post("/api/series", json={"name": " "}).status_code == 422
    assert client.post("/api/series", json={"name": "X", "language": "tlh"}).status_code == 422


def test_new_chapters_go_in_their_series(client):
    def create(**form):
        response = client.post("/api/workspace/create", files={"files": PNG}, data=form)
        return response.json()["workspace"] if response.status_code == 200 else response.status_code

    new = client.post("/api/series", json={"name": "Toradora"}).json()["series"]
    first = create(name="Chapter 10", series_id=new["series_id"])
    assert first["series_name"] == "Toradora"
    create(name="Chapter 2", series_id=new["series_id"])
    assert names(listed(client)["Toradora"]) == ["Chapter 2", "Chapter 10"]
    assert create(name="One-shot")["series_name"] == "One-shot"
    assert create(name="Lost", series_id="series_00000000") == 404
    assert "Lost" not in listed(client)


def test_renaming_and_changing_the_language(client):
    series = listed(client)["Test"]
    assert series["language"] == "ja"
    url = f"/api/series/{series['series_id']}"
    assert client.patch(url, json={"name": "Tsuzura-senpai"}).status_code == 200
    assert client.patch(url, json={"name": "  "}).status_code == 422
    assert client.patch(url, json={"language": "zh-Hant"}).status_code == 200
    assert listed(client)["Tsuzura-senpai"]["language"] == "zh-Hant"
    assert client.patch("/api/workspace/chapter_test", json={"name": "Chapter 1"}).status_code == 200
    assert names(listed(client)["Tsuzura-senpai"]) == ["Chapter 1"]


@pytest.mark.parametrize("series_id", ["series_00000000", "..", "series_../../x"])
def test_unknown_series_are_refused(client, series_id):
    body = {"series_id": series_id}
    assert client.patch("/api/workspace/chapter_test", json=body).status_code == 404


def test_a_damaged_series_hides_neither_its_chapter_nor_the_others(client, chapters, workspace):
    chapters("Fine")
    series_id = listed(client)["Test"]["series_id"]
    (series_store.folder_of(series_id) / "series.json").write_text("{", encoding="utf-8")
    assert "Fine" in listed(client)
    assert "Test" in [w["name"] for w in client.get("/api/workspace").json()["workspaces"]]


RITSU = {"id": "c1", "ja": "律", "en": "Ritsu", "x": 10}
TSUZURA = {"id": "c2", "ja": "つづら", "en": "Tsuzura", "notes": "A year above Ritsu."}
EXES = {"id": "r1", "a": "c1", "b": "c2", "label": "exes", "a_calls_b": "Tsuzura-senpai"}


def test_what_a_series_knows_is_saved_whole(client):
    url, empty = known(client)
    assert (empty["honorifics"], empty["characters"], empty["terms"]) == (True, [], [])
    loose = {"id": "r2", "a": "c1", "b": "gone"}
    story = {
        "honorifics": False,
        "characters": [RITSU, TSUZURA],
        "relationships": [EXES, loose],
        "terms": [{"source": "元カノ", "target": ""}],  # still being typed
    }
    assert client.put(f"{url}/knowledge", json=story).status_code == 200
    saved = known(client)[1]
    assert saved["honorifics"] is False
    assert [c["en"] for c in saved["characters"]] == ["Ritsu", "Tsuzura"]
    assert [r["id"] for r in saved["relationships"]] == ["r1"]
    assert listed(client)["Test"]["language"] == "ja"  # the rest of the series is still there
    client.patch(url, json={"name": "Renamed"})
    assert known(client, "Renamed")[1] == saved


@pytest.mark.parametrize("bad", [{"id": "../x"}, {"id": "c", "face": "../../secret.jpg"}])
def test_odd_characters_are_refused(client, bad):
    url, before = known(client)
    assert client.put(f"{url}/knowledge", json={"characters": [bad]}).status_code == 422
    assert known(client)[1] == before


def test_a_face_is_cut_from_a_page(client, chapters):
    url, _ = known(client)
    square = {"workspace_id": "chapter_test", "page_id": "1", "x": 250, "y": -20, "size": 100}
    face = client.post(f"{url}/face", json=square).json()["face"]
    folder = series_store.folder_of(listed(client)["Test"]["series_id"])
    with Image.open(folder / face) as image:
        assert image.size == (256, 256)
    # A chapter of another series has nothing to do with this one
    other = chapters("Other")
    assert client.post(f"{url}/face", json={**square, "workspace_id": other}).status_code == 404

    known(client)
    assert (folder / face).exists()  # not used, but undo may still want it
    os.utime(folder / face, (1000, 1000))
    client.put(f"{url}/knowledge", json={"characters": [{**RITSU, "face": face}]})
    known(client)
    assert (folder / face).exists()
    client.put(f"{url}/knowledge", json={"characters": [RITSU]})
    known(client)
    assert not (folder / face).exists()


def test_a_name_is_changed_on_finished_pages_and_back(client, workspace, read_state):
    url, _ = known(client)
    state = read_state()
    state["pages"][0]["bubbles"] = [
        {"id": 1, "en_text": "Tsudzura!"}, {"id": 2, "en_text": "Edited since"}, {"id": 3}
    ]
    state["pages"][0]["translations"] = [{"ja": "つづら", "x": 1, "y": 1, "en": "Tsudzura!", "how": ""}]
    workspace.write_text(json.dumps(state), encoding="utf-8")
    texts = client.get(f"{url}/texts").json()["texts"]
    assert [(t["page_id"], t["bubble_id"], t["text"]) for t in texts] == [
        ("1", 1, "Tsudzura!"), ("1", 2, "Edited since")
    ]

    def change(*changes):
        items = [
            {"workspace_id": w, "page_id": "1", "bubble_id": i, "before": b, "after": a}
            for w, i, b, a in changes
        ]
        return client.post(f"{url}/texts", json={"changes": items}).json()["changed"]

    renamed = ("chapter_test", 1, "Tsudzura!", "Tsuzura!")
    assert change(renamed, ("chapter_test", 2, "Before", "After"), ("elsewhere", 1, "a", "b")) == 1
    page = read_state()["pages"][0]
    assert [b.get("en_text") for b in page["bubbles"]] == ["Tsuzura!", "Edited since", None]
    assert page["translations"][0]["en"] == "Tsuzura!"
    assert change(("chapter_test", 1, "Tsuzura!", "Tsudzura!")) == 1
    assert read_state() == state


def test_a_series_goes_to_another_computer_with_its_faces(client, chapters):
    chapters("Other")
    url, _ = known(client)
    square = {"workspace_id": "chapter_test", "page_id": "1", "x": 0, "y": 0, "size": 100}
    face = client.post(f"{url}/face", json=square).json()["face"]
    story = {"characters": [{**RITSU, "face": face}, TSUZURA], "relationships": [EXES]}
    client.put(f"{url}/knowledge", json=story)
    file = client.get(f"{url}/export").json()
    assert list(file["faces"]) == [face] and "name" not in file

    other, before = known(client, "Other")
    read = client.post(f"{other}/import", json=file).json()
    new = read["characters"][0]["face"]
    assert new != face
    assert (series_store.folder_of(listed(client)["Other"]["series_id"]) / new).exists()
    assert read["relationships"][0]["label"] == "exes"
    assert known(client, "Other")[1] == before  # the manager decides what to add


def test_files_that_are_not_a_series_or_hold_odd_pictures(client):
    url, _ = known(client)
    assert client.post(f"{url}/import", json={"characters": []}).status_code == 422
    wide = io.BytesIO()
    Image.new("RGB", (300, 10)).save(wide, "PNG")
    odd = {"a": "not base64!", "b": "aGVsbG8=", "c": base64.b64encode(wide.getvalue()).decode()}
    assert series_faces.unpack(listed(client)["Test"]["series_id"], odd) == {}


def test_a_chapter_has_a_summary(client):
    long = "They meet again at the library."
    assert client.patch("/api/workspace/chapter_test", json={"summary": long}).status_code == 200
    chapter = listed(client)["Test"]["chapters"][0]
    assert (chapter["summary"], chapter["name"]) == (long, "Test")
    client.patch("/api/workspace/chapter_test", json={"summary": ""})
    assert listed(client)["Test"]["chapters"][0]["summary"] == ""

import json
import os
from pathlib import Path

import pytest

from services import series_store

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
    assert client.get(f"/api/workspace/{old}").json()["workspace"]["glossary"] == terms
    after = read_state()
    assert after.pop("series_id") == series["Test"]["series_id"]
    assert after == before
    assert workspace.stat().st_mtime == 1000  # still in its place among the recent ones
    assert listed(client).keys() == series.keys()  # looking again adds nothing


def test_chapters_of_one_series_share_their_terms(client, chapters, workspace):
    other = chapters("Chapter 2")
    series_id = listed(client)["Test"]["series_id"]
    assert client.patch(f"/api/workspace/{other}", json={"series_id": series_id}).status_code == 200
    assert names(listed(client)["Test"]) == ["Chapter 2", "Test"]
    assert "Chapter 2" not in listed(client)  # its own series had nothing in it
    assert client.get(f"/api/workspace/{other}").json()["workspace"]["series_name"] == "Test"

    terms = [{"source": "先輩", "target": "senpai"}]
    client.put(f"/api/workspace/{other}/glossary", json={"glossary": terms})
    assert client.get("/api/workspace/chapter_test").json()["workspace"]["glossary"] == terms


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
    assert (first["series_name"], first["glossary"]) == ("Toradora", [])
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
    (series_store._folder(series_id) / "series.json").write_text("{", encoding="utf-8")
    assert "Fine" in listed(client)
    assert "Test" in [w["name"] for w in client.get("/api/workspace").json()["workspaces"]]

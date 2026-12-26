import json
import os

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


def test_a_series_with_chapters_is_not_deleted(client):
    series = listed(client)["Test"]
    assert client.delete(f"/api/series/{series['series_id']}").status_code == 409
    assert names(listed(client)["Test"]) == ["Test"]


def test_new_chapters_go_in_a_new_or_an_existing_series(client):
    def create(**form):
        response = client.post("/api/workspace/create", files={"files": PNG}, data=form)
        return response.json()["workspace"] if response.status_code == 200 else response.status_code

    first = create(name="Chapter 10", series_name=" Toradora ")
    assert (first["series_name"], first["glossary"]) == ("Toradora", [])
    create(name="Chapter 2", series_id=first["series_id"])
    assert names(listed(client)["Toradora"]) == ["Chapter 2", "Chapter 10"]
    assert create(name="One-shot")["series_name"] == "One-shot"
    assert create(name="Lost", series_id="series_00000000") == 404
    assert "Lost" not in listed(client)


def test_renaming(client):
    series = listed(client)["Test"]
    url = f"/api/series/{series['series_id']}"
    assert client.patch(url, json={"name": "Tsuzura-senpai"}).status_code == 200
    assert client.patch(url, json={"name": "  "}).status_code == 422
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

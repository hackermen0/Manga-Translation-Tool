"""Adding, listing and removing the user's own fonts."""

from pathlib import Path

import pytest

BUNDLED = Path(__file__).resolve().parent.parent / "Frontend" / "static" / "fonts"
FREE = {"Bangers", "ComicNeue", "CoveredByYourGrace", "LuckiestGuy", "PatrickHand", "PermanentMarker"}


def add(client, data, name="font.ttf"):
    return client.post("/api/fonts", files={"file": (name, data)})


def test_a_font_is_kept_outside_the_project_and_served_back(client, tmp_path):
    data = (BUNDLED / "ComicNeue-BoldItalic.ttf").read_bytes()
    added = add(client, data).json()
    assert (added["family"], added["weight"], added["style"]) == ("Comic Neue", 700, "italic")
    assert [p.name for p in (tmp_path / "config" / "fonts").iterdir()] == [added["id"]]
    assert client.get("/api/fonts").json() == {"fonts": [added]}
    assert client.get(f"/api/fonts/{added['id']}").content == data

    assert add(client, data, "again.ttf").json() == added
    assert len(client.get("/api/fonts").json()["fonts"]) == 1


def test_a_removed_font_is_gone(client):
    font_id = add(client, (BUNDLED / "Bangers-Regular.ttf").read_bytes()).json()["id"]
    assert client.delete(f"/api/fonts/{font_id}").status_code == 200
    assert client.get("/api/fonts").json() == {"fonts": []}
    assert client.get(f"/api/fonts/{font_id}").status_code == 404
    assert client.delete(f"/api/fonts/{font_id}").status_code == 404


@pytest.mark.parametrize(
    "data, reason",
    [
        (b"PK\x03\x04 and so on", "zip"),
        (b"<html>", ".ttf and .otf"),
        (b"", ".ttf and .otf"),
        (b"\x00\x01\x00\x00 cut off", "damaged"),
    ],
)
def test_other_files_are_refused_with_the_reason(client, data, reason):
    response = add(client, data)
    assert response.status_code == 400
    assert reason in response.json()["detail"]
    assert client.get("/api/fonts").json() == {"fonts": []}


def test_only_fonts_can_be_reached(client, tmp_path):
    (tmp_path / "config" / "fonts").mkdir(parents=True)
    (tmp_path / "config" / "translation.json").write_text("{}")
    for name in ("..%2Ftranslation.json", "..%5Ctranslation.json", "translation.json"):
        assert client.get(f"/api/fonts/{name}").status_code == 404
        assert client.delete(f"/api/fonts/{name}").status_code == 404
    assert (tmp_path / "config" / "translation.json").exists()


def test_a_damaged_font_does_not_hide_the_others(client, tmp_path):
    added = add(client, (BUNDLED / "Bangers-Regular.ttf").read_bytes()).json()
    (tmp_path / "config" / "fonts" / f"{'0' * 24}.ttf").write_bytes(b"\x00\x01\x00\x00")
    assert client.get("/api/fonts").json() == {"fonts": [added]}


def test_the_project_only_contains_free_fonts():
    """Others may not be passed on. Users add those themselves."""
    fonts = {p.stem.split("-")[0] for p in BUNDLED.iterdir() if p.suffix.lower() in (".ttf", ".otf")}
    assert fonts == FREE

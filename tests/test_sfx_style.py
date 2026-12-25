"""Measuring drawn sound effects, and keeping the result with the page."""

import cv2
import numpy as np
import pytest

from services.page_eraser import polygon_region
from sfx_style.measure import measure

URL = "/api/workspace/chapter_test"
BARS = [((-30, -45), (30, -45)), ((-30, -10), (30, -10)), ((0, -45), (0, 25))]


def draw(fill, turn=0.0, outline=3, width=14):
    """Two letters, one below the other, on artwork-grey paper with a white rim."""
    page = np.full((400, 300, 3), 170, np.uint8)
    shape = np.zeros(page.shape[:2], np.uint8)
    cos, sin = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    for middle in (130, 245):
        for ends in BARS:
            ends = [(int(150 + x * cos - y * sin), int(middle + x * sin + y * cos)) for x, y in ends]
            cv2.line(shape, *ends, 255, width)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    page[cv2.dilate(shape, kernel) > 0] = 255
    page[shape > 0] = 0
    if fill != "solid":
        inner = cv2.distanceTransform(shape, cv2.DIST_L2, 5) > outline
        page[inner] = 255
        if fill == "tone":
            page[inner] = 190
    corners = [(85, 60), (215, 60), (215, 300), (85, 300)]
    return page, polygon_region(corners, page.shape, True).mask


@pytest.mark.parametrize("fill", ["solid", "tone", "hollow"])
def test_fill_edge_and_line_are_recognised(fill):
    style = measure(*draw(fill))
    assert (style["kind"], style["fill"], style["confident"]) == ("sfx", fill, True)
    assert 3 <= style["edge"] <= 6
    assert abs(style["stroke"] - 14) <= 3
    if fill != "solid":
        assert abs(style["outline"] - 3) <= 1.5
        assert abs(style["tone"] - (255 if fill == "hollow" else 190)) <= 15
    first, last = style["spine"][0], style["spine"][-1]
    assert style["vertical"] and last["y"] - first["y"] > 150
    assert abs(first["x"] - 150) < 15 and abs(last["x"] - 150) < 15


def test_lean_follows_the_letters_and_its_direction():
    leans = [measure(*draw("solid", turn))["tilt"] for turn in (-12, 0, 12)]
    assert leans[0] < -4 and leans[1] == 0 and leans[2] > 4


def test_a_small_last_letter_counts_but_a_speck_beside_the_word_does_not():
    page = np.full((400, 300, 3), 255, np.uint8)
    cv2.line(page, (100, 100), (200, 100), (0, 0, 0), 12)
    cv2.line(page, (150, 100), (130, 160), (0, 0, 0), 12)
    region = polygon_region([(60, 60), (240, 60), (240, 260), (60, 260)], page.shape, True).mask
    alone = measure(page, region)
    assert not alone["vertical"]

    speck, small = page.copy(), page.copy()
    cv2.line(speck, (80, 125), (80, 145), (0, 0, 0), 12)
    cv2.line(small, (165, 215), (155, 235), (0, 0, 0), 12)
    assert measure(speck, region)["spine"] == alone["spine"]
    word = measure(small, region)
    assert word["vertical"] and word["spine"][-1]["y"] > 215


def test_specks_beside_thick_letters_do_not_matter():
    page = np.full((400, 400, 3), 255, np.uint8)
    cv2.line(page, (120, 100), (280, 100), (0, 0, 0), 44)
    cv2.line(page, (200, 100), (200, 300), (0, 0, 0), 44)
    region = polygon_region([(60, 40), (340, 40), (340, 360), (60, 360)], page.shape, True).mask
    alone = measure(page, region)
    cv2.circle(page, (236, 180), 3, (0, 0, 0), -1)
    beside = measure(page, region)
    assert beside["confident"] and beside["roughness"] == alone["roughness"]


def test_lines_of_text_are_captions():
    page = np.full((400, 300, 3), 255, np.uint8)
    for column in (110, 150, 190):
        for row in range(8):
            cv2.putText(page, "E", (column, 80 + row * 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 3)
    region = polygon_region([(95, 45), (220, 45), (220, 310), (95, 310)], page.shape, True)
    assert measure(page, region.mask)["kind"] == "caption"


def test_nothing_to_read_falls_back_to_the_region():
    page = np.full((400, 300, 3), 255, np.uint8)
    region = polygon_region([(100, 50), (140, 50), (140, 250), (100, 250)], page.shape, True)
    style = measure(page, region.mask)
    assert not style["confident"] and style["vertical"]
    assert style["spine"][0]["y"] == 50 and style["spine"][-1]["y"] > 240


def test_styles_are_read_without_saving_and_survive_a_save(client, workspace, read_state):
    page, _ = draw("hollow")
    cv2.imwrite(str(workspace.parent / "original" / "page_01.png"), page)
    corners = [{"x": x, "y": y} for x, y in [(85, 60), (215, 60), (215, 300), (85, 300)]]
    bubble = {"id": 3, "points": corners, "en_text": "GULP", "is_sfx": True}
    before = read_state()
    response = client.post(f"{URL}/page/1/sfx-style", json={"bubbles": [bubble]})
    assert response.status_code == 200 and read_state() == before

    (found,) = response.json()["styles"]
    assert found["id"] == 3 and found["style"]["fill"] == "hollow"
    assert 45 < found["style"]["spine"][0]["x"] < 85  # relative to the region

    bubble["typeset"] = {"sfx": {**found["style"], "arrange": "stacked", "turn": 15, "curve": -0.5}}
    client.put(f"{URL}/page/1/typesetting", json={"bubbles": [bubble]})
    saved = read_state()["pages"][0]["bubbles"][0]
    assert saved["en_text"] == "GULP"
    sfx = saved["typeset"]["sfx"]
    assert (sfx["arrange"], sfx["turn"], sfx["curve"]) == ("stacked", 15, -0.5)
    assert saved["typeset"]["sfx"]["spine"] == found["style"]["spine"]

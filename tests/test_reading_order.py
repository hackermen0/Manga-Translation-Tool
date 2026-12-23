"""Bubbles are read right to left within a row, and rows top to bottom."""

from ocr.pipeline import MangaOCRPipeline


def bubble(name, x1, y1):
    return {"name": name, "bbox": {"x1": x1, "y1": y1, "x2": x1 + 100, "y2": y1 + 100}}


def order(bubbles, row_tolerance=200):
    pipeline = MangaOCRPipeline(
        "unused.pt", row_tolerance=row_tolerance, detector=object(), processor=object()
    )
    return pipeline._sort_by_reading_order(bubbles)


def test_right_to_left_then_top_to_bottom():
    result = order(
        [
            bubble("bottom-left", 0, 900),
            bubble("top-left", 0, 40),
            bubble("bottom-right", 600, 880),
            bubble("top-right", 600, 0),
        ]
    )
    assert [b["name"] for b in result] == [
        "top-right",
        "top-left",
        "bottom-right",
        "bottom-left",
    ]
    assert [b["bubble_id"] for b in result] == [0, 1, 2, 3]


def test_row_tolerance_decides_what_shares_a_row():
    bubbles = [bubble("right-lower", 600, 150), bubble("left-higher", 0, 0)]
    assert order(bubbles, row_tolerance=200)[0]["name"] == "right-lower"
    assert order(bubbles, row_tolerance=100)[0]["name"] == "left-higher"


def test_empty_page():
    assert order([]) == []

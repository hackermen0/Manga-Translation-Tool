"""Decides which bubbles are worth asking Gemini about, so that nothing is paid for twice.

Every answer is remembered with the page: the Japanese it was for, where that was, and
the English. A bubble is only sent if there is no usable answer yet.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

NEAR_PX = 30  # a region moved less than this is still the same one
MAX_ANSWERS = 500


def box_of(bubble: dict) -> tuple[int, int, int, int]:
    points = bubble.get("points") or [{"x": 0, "y": 0}]
    xs, ys = [p["x"] for p in points], [p["y"] for p in points]
    return int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))


def _centre(bubble: dict) -> tuple[int, int]:
    x1, y1, x2, y2 = box_of(bubble)
    return (x1 + x2) // 2, (y1 + y2) // 2


def _japanese(bubble: dict) -> str:
    return (bubble.get("ja_text") or "").strip()


def _english(bubble: dict) -> str:
    return (bubble.get("en_text") or "").strip()


def punctuation_only(text: str) -> str:
    """The English for a bubble with nothing but punctuation, or '' if it has any words."""
    plain = unicodedata.normalize("NFKC", text).replace("・", ".").replace("〜", "~")
    plain = re.sub(r"\s", "", plain)
    if not re.fullmatch(r"[.!?~]+", plain):
        return ""
    return re.sub(r"\.{2,}", "...", plain)


@dataclass
class Plan:
    ask: list[dict] = field(default_factory=list)
    """Bubbles to send."""
    free: dict[int, str] = field(default_factory=dict)
    """English for bubbles that need no request, by bubble id."""
    already: int = 0
    """How many were translated before and are left alone."""


def make_plan(
    bubbles: list[dict], answers: list[dict], how: str, with_image: bool,
    again: bool = False, only: int | None = None,
) -> Plan:
    """
    `how` names the model and whether it sees the page. `again` asks about everything, even
    if there is an answer already. `only` looks at one bubble, and asks again if it has English.
    """
    plan = Plan()
    for bubble in bubbles:
        if only is not None and bubble["id"] != only:
            continue
        ja, en = _japanese(bubble), _english(bubble)
        forced = again or (only is not None and bool(en))
        if not forced:
            x, y = _centre(bubble)
            here = [
                a for a in answers if abs(a["x"] - x) <= NEAR_PX and abs(a["y"] - y) <= NEAR_PX
            ]
            same = next((a for a in here if a["ja"] == ja), None)
            # The Japanese was corrected, and the English is still what Gemini made of the old.
            outdated = not same and any(a["en"] and a["en"] == en for a in here)
            if en and not outdated:
                plan.already += 1
                continue
            if same and same["en"]:
                plan.free[bubble["id"]] = same["en"]
                continue
            if same and same["how"] == how and only is None:
                plan.already += 1  # Gemini found nothing to translate there
                continue
        # Sound effects read as punctuation are often misread, but only the page can show that.
        misread = bubble.get("is_sfx") and with_image
        if not misread and (simple := punctuation_only(ja)):
            plan.free[bubble["id"]] = simple
        elif ja or with_image:
            plan.ask.append(bubble)
    return plan


def unchanged(bubble: dict, before: dict | None) -> bool:
    return before is not None and all(
        read(bubble) == read(before) for read in (_japanese, _english, _centre)
    )


def remember(answers: list[dict], asked: list[dict], texts: dict[int, str], how: str) -> list[dict]:
    """The remembered answers with the new ones added. Those Gemini skipped are left out."""
    new = []
    for bubble in asked:
        if bubble["id"] in texts:
            x, y = _centre(bubble)
            new.append(
                {"ja": _japanese(bubble), "x": x, "y": y, "en": texts[bubble["id"]], "how": how}
            )
    replaced = {(a["ja"], a["x"], a["y"]) for a in new}
    return ([a for a in answers if (a["ja"], a["x"], a["y"]) not in replaced] + new)[-MAX_ANSWERS:]


def reading_order(bubbles: list[dict], width: int, height: int) -> list[dict]:
    """Right to left, top to bottom; the right-hand page of a spread comes first."""

    def key(bubble: dict):
        x, y = _centre(bubble)
        return (width > height and x < width / 2, y)

    ordered: list[dict] = []
    row: list[dict] = []
    for bubble in sorted(bubbles, key=key):
        if row and (key(bubble)[0] != key(row[0])[0] or key(bubble)[1] - key(row[0])[1] > height * 0.1):
            ordered += sorted(row, key=lambda b: -_centre(b)[0])
            row = []
        row.append(bubble)
    return ordered + sorted(row, key=lambda b: -_centre(b)[0])


def context_for(asked: list[dict], ordered: list[dict]) -> list[dict]:
    """A few translated neighbours of the bubbles sent, when only part of a page is."""
    ids = {b["id"] for b in asked}
    near = set()
    for i, bubble in enumerate(ordered):
        if bubble["id"] in ids:
            near.update(range(max(0, i - 2), min(len(ordered), i + 2)))
    return [
        b for i, b in enumerate(ordered)
        if i in near and b["id"] not in ids and _japanese(b) and _english(b)
        and not punctuation_only(_japanese(b))
    ][:6]


def terms_in(glossary: list[dict[str, str]], bubbles: list[dict]) -> list[dict[str, str]]:
    """The glossary entries this page may need. Two characters in a row are enough, since
    names are often partly misread."""
    text = text_of(bubbles)
    return [
        e for e in glossary
        if e["source"].strip() and e["target"].strip() and appears_in(e["source"], text)
    ]


def text_of(bubbles: list[dict]) -> str:
    return "\n".join(_japanese(b) for b in bubbles)


def appears_in(source: str, text: str) -> bool:
    pairs = [source[i : i + 2] for i in range(len(source) - 1)] or [source]
    return any(pair in text for pair in pairs)

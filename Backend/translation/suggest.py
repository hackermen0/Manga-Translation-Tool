"""Asks Gemini once per chapter who is in it, how they are related and what happens.

Only the Japanese is sent. The answers are suggestions: the user decides what to keep.
"""

from __future__ import annotations

import re

from .plan import punctuation_only
from .story import name_of
from .translate import estimate_tokens

MAX_OUTPUT = 3000
# A chapter of 39 pages took 1,000, thinking included. Only used to say what it will cost.
USUAL_OUTPUT = 1200
MAX_FIELD = 300

INSTRUCTIONS = """\
You prepare notes for people who translate a manga into English. The input is the Japanese \
text of one chapter in reading order, one line per speech bubble, as page|text. It was read by \
OCR, so parts are misread, and nothing marks who is speaking.
Reply only with lines in these forms. Leave a field empty if the text does not show it.
person|name in Japanese|name in English letters|pronouns|role in the story|way of speaking|looks
pair|person|person|how they are related|what the first calls the second|what the second calls the first
term|Japanese|English|note
joke|Japanese|English|when it comes back or why it is funny
setting|one sentence on the setting and tone of the story
summary|two or three sentences on what happens in this chapter
- person: people who matter to the story, the most important first, at most 10. Write names in \
Japanese exactly as in the text, without honorifics, and in English with the given name first. \
Pronouns are he/him, she/her or they/them.
- pair: name both people as in their person lines. What they call each other is in English \
letters with the honorific, like Tanaka-san.
- term: names of places, schools, groups and works, and words that need the same English every \
time, at most 15. No ordinary words and no names of people.
- joke: only puns and lines that come back, at most 5.
- Everything except Japanese names and words is in English, in as few words as possible."""


def lines_of(pages: list[tuple[str, list[dict]]]) -> list[str]:
    """The words of a chapter. `pages` are page numbers with their bubbles in reading order."""
    lines = []
    for page_id, bubbles in pages:
        for bubble in bubbles:
            text = re.sub(r"\s+", " ", bubble.get("ja_text") or "").replace("|", "｜").strip()
            if text and not bubble.get("is_sfx") and not punctuation_only(text):
                lines.append(f"{page_id}|{text}")
    return lines


def write_request(lines: list[str], known: dict) -> tuple[str, str]:
    instructions = INSTRUCTIONS
    people = [
        f"{c['ja'].strip()} = {name_of(c)}" if c["ja"].strip() else name_of(c)
        for c in known["characters"]
        if name_of(c)
    ]
    if people:
        instructions += (
            "\nThese people are known already. Use the same names, and only list them again to "
            "add something: " + "; ".join(people)
        )
    terms = [t["source"].strip() for t in known["terms"] + known["jokes"] if t["source"].strip()]
    if terms:
        instructions += "\nLeave out these terms and jokes, which are known: " + "; ".join(terms)
    return instructions, "\n".join(lines)


def estimate(lines: list[str], known: dict) -> tuple[int, int]:
    """About how many tokens go in and come out."""
    instructions, text = write_request(lines, known)
    return estimate_tokens(instructions) + estimate_tokens(text), USUAL_OUTPUT


def read_suggestions(reply: str) -> dict:
    """The parts of a series' knowledge that were suggested, and a summary of the chapter."""
    found: dict = {
        "characters": [], "relationships": [], "terms": [], "jokes": [], "notes": "", "summary": "",
    }
    people: dict[str, str] = {}
    pairs = []
    for line in reply.splitlines():
        kind, *fields = [part.strip()[:MAX_FIELD] for part in line.strip(" -*").split("|")]
        fields += [""] * 6
        kind = kind.lower()
        if kind == "person" and (fields[0] or fields[1]):
            if (fields[0] or fields[1]).lower() in people:
                continue
            character_id = f"s{len(found['characters']) + 1}"
            people |= {name.lower(): character_id for name in fields[:2] if name}
            keys = ("ja", "en", "pronouns", "role", "voice", "looks")
            found["characters"].append({"id": character_id, **dict(zip(keys, fields))})
        elif kind == "pair":
            pairs.append(fields)
        elif kind in ("term", "joke") and fields[0] and (fields[1] or kind == "joke"):
            found[f"{kind}s"].append(dict(zip(("source", "target", "note"), fields)))
        elif kind in ("setting", "summary"):
            # A summary is longer than a field, and may hold a |.
            text = " ".join(line.split("|", 1)[1].split())[:1500]
            found["notes" if kind == "setting" else "summary"] = text
    for a, b, label, a_calls_b, b_calls_a, *_ in pairs:
        ids = people.get(a.lower()), people.get(b.lower())
        if all(ids) and ids[0] != ids[1]:
            found["relationships"].append({
                "id": f"r{len(found['relationships']) + 1}", "a": ids[0], "b": ids[1],
                "label": label, "a_calls_b": a_calls_b, "b_calls_a": b_calls_a,
            })
    return found

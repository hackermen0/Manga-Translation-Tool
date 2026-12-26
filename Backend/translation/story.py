"""What Gemini is told about the story for one page: only what the page needs, in short lines.

It gets no pictures of faces and never the whole series. A page with nothing but sound effects
gets none of this, as it would only cost more.
"""

from __future__ import annotations

from .plan import appears_in

MAX_PEOPLE = 8
LINES_BEFORE = 8
MAX_NOTES = 1200  # characters; more would cost on every page


def background(
    known: dict,
    page_text: str,
    summary: str = "",
    last_summary: str = "",
    lines_before: list[str] | None = None,
    with_looks: bool = False,
) -> list[str]:
    """
    `summary` is of this chapter and `last_summary` of the one before. `lines_before` is the
    English just before this page. Looks only help when Gemini sees the page.
    """
    lines = []
    people = choose_people(known, page_text)
    if people:
        lines.append("The main people in the story:")
        lines += [f"- {_describe(person, with_looks)}" for person in people]
        lines += [f"- {line}" for line in _relationships(known, people)]
        lines.append(
            "Use these names. Work out from the content and the way of speaking who says each "
            "line and to whom."
        )
    for joke in known["jokes"]:
        if joke["source"].strip() and appears_in(joke["source"], page_text):
            english = f" = {joke['target']}" if joke["target"].strip() else ""
            note = f" ({joke['note']})" if joke["note"].strip() else ""
            lines.append(f"Running joke: {joke['source']}{english}{note}")
    if known["notes"].strip():
        lines.append(f"About the story: {_one_line(known['notes'])}")
    if last_summary.strip():
        lines.append(f"The last chapter: {_one_line(last_summary)}")
    if summary.strip():
        lines.append(f"This chapter as a whole: {_one_line(summary)}")
    if lines_before:
        lines.append("Just before this page: " + " / ".join(lines_before[-LINES_BEFORE:]))
    lines.append(
        "Keep Japanese honorifics, like -san, -kun and -senpai, and Senpai on its own."
        if known["honorifics"]
        else "Leave out Japanese honorifics like -san and -senpai."
    )
    return lines


def choose_people(known: dict, page_text: str) -> list[dict]:
    """Those named on the page first, then those with the most relationships."""
    ties = [end for r in known["relationships"] for end in (r["a"], r["b"])]
    people = [c for c in known["characters"] if c["en"].strip() or c["ja"].strip()]
    people.sort(key=lambda c: (not _is_named(c, page_text), -ties.count(c["id"])))
    return people[:MAX_PEOPLE]


def _is_named(person: dict, page_text: str) -> bool:
    return bool(person["ja"].strip()) and appears_in(person["ja"].strip(), page_text)


def name_of(person: dict) -> str:
    return person["en"].strip() or person["ja"].strip()


def _describe(person: dict, with_looks: bool) -> str:
    name = name_of(person)
    if person["en"].strip() and person["ja"].strip():
        name += f" ({person['ja'].strip()})"
    if person["pronouns"].strip():
        name += f", {person['pronouns'].strip()}"
    facts = [
        person["role"],
        person["voice"] and f"speaks: {person['voice']}",
        person["looks"] and with_looks and f"looks: {person['looks']}",
        person["notes"],
    ]
    facts = [_one_line(fact) for fact in facts if fact and fact.strip()]
    return name + (f": {'; '.join(facts)}" if facts else "")


def _relationships(known: dict, people: list[dict]) -> list[str]:
    names = {c["id"]: name_of(c) for c in people}
    lines = []
    for r in known["relationships"]:
        if r["a"] not in names or r["b"] not in names:
            continue
        a, b = names[r["a"]], names[r["b"]]
        facts = [
            r["label"].strip(),
            r["a_calls_b"].strip() and f'{a} calls {b} "{r["a_calls_b"].strip()}"',
            r["b_calls_a"].strip() and f'{b} calls {a} "{r["b_calls_a"].strip()}"',
        ]
        if any(facts):
            lines.append(f"{a} and {b}: {'; '.join(fact for fact in facts if fact)}")
    return lines


def _one_line(text: str) -> str:
    return " ".join(text.split())[:MAX_NOTES]

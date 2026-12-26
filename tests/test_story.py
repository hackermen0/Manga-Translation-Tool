"""What Gemini is told about the story, and what it suggests for it."""

import json

import pytest

from models import Knowledge
from services import series_store
from translation import story, suggest

RITSU = {"id": "a", "ja": "律", "en": "Ritsu", "pronouns": "he/him", "role": "lead", "looks": "glasses"}
TSUZURA = {"id": "b", "ja": "津々楽", "en": "Tsuzura", "voice": "teasing"}
EXES = {"id": "r", "a": "a", "b": "b", "label": "exes", "a_calls_b": "Tsuzura-senpai"}


def known(**parts):
    return Knowledge.model_validate(parts).model_dump()


def test_a_page_gets_people_relationships_and_what_happened():
    series = known(
        characters=[RITSU, TSUZURA],
        relationships=[EXES],
        jokes=[{"source": "元カノだから", "target": "because I'm your ex"}, {"source": "やれやれ"}],
        notes="A romantic\ncomedy.",
    )
    text = "\n".join(story.background(
        series, "元カノだからね", summary="They ride the bus.", last_summary="They met.",
        lines_before=[f"line {i}" for i in range(20)],
    ))
    assert "- Ritsu (律), he/him: lead\n" in text
    assert "- Tsuzura (津々楽): speaks: teasing" in text
    assert '- Ritsu and Tsuzura: exes; Ritsu calls Tsuzura "Tsuzura-senpai"' in text
    assert "because I'm your ex" in text and "やれやれ" not in text
    assert "A romantic comedy." in text
    assert "They ride the bus." in text and "They met." in text
    assert "line 12 / " in text and "line 11" not in text
    assert "Keep Japanese honorifics" in text
    assert "glasses" not in text
    assert "looks: glasses" in "\n".join(story.background(series, "", with_looks=True))


def test_a_series_that_knows_nothing_adds_only_the_rule_for_honorifics():
    assert len(story.background(known(), "竜児")) == 1
    assert "Leave out" in story.background(known(honorifics=False), "")[0]
    # Someone without a name yet, and a line that says nothing, are left out
    nameless = known(characters=[RITSU, {"id": "x", "notes": "?"}],
                     relationships=[{"id": "r", "a": "a", "b": "x"}])
    assert [c["id"] for c in story.choose_people(nameless, "")] == ["a"]


def test_with_many_people_those_on_the_page_come_first():
    crowd = [{"id": f"c{i}", "ja": f"人物{i:02}番", "en": f"P{i}"} for i in range(20)]
    crowd[15]["ja"], crowd[12]["ja"] = "竜児", "大河"
    series = known(characters=crowd, relationships=[{"id": "r", "a": "c12", "b": "c3"}])
    chosen = [c["en"] for c in story.choose_people(series, "竜児！")]
    assert chosen[0] == "P15" and {"P3", "P12"} == set(chosen[1:3])
    assert len(chosen) == story.MAX_PEOPLE


def test_the_chapter_is_sent_without_effects_or_punctuation_and_with_what_is_known():
    bubbles = [
        {"id": 1, "ja_text": "おはよう\n律|くん"}, {"id": 2, "ja_text": "ドン", "is_sfx": True},
        {"id": 3, "ja_text": "．．．！"}, {"id": 4},
    ]
    lines = suggest.lines_of([("3", bubbles)])
    assert lines == ["3|おはよう 律｜くん"]
    plain, text = suggest.write_request(lines, known())
    assert text == lines[0] and "known already" not in plain
    more, _ = suggest.write_request(
        lines, known(characters=[RITSU], terms=[{"source": "元カノ", "target": "ex"}])
    )
    assert "律 = Ritsu" in more and more.endswith("known: 元カノ")


REPLY = """Here you go:
- person|律|Ritsu|he/him|lead|polite|glasses
person|津々楽|Tsuzura|she/her
person|律|Ritsu again
person|||
pair|律|tsuzura|exes|Tsuzura-senpai|Ritsu-kun
pair|律|Nobody|friends
term|桜木町|Sakuragicho|bus stop
term|無|
joke|元カノだから||she says it a lot
setting|A romantic comedy.
summary|They meet. She says "a|b"."""


def test_suggestions_are_read_line_by_line():
    found = suggest.read_suggestions(REPLY)
    assert [(c["ja"], c["en"]) for c in found["characters"]] == [("律", "Ritsu"), ("津々楽", "Tsuzura")]
    assert found["characters"][0]["looks"] == "glasses"
    (pair,) = found["relationships"]
    assert (pair["a"], pair["b"], pair["b_calls_a"]) == ("s1", "s2", "Ritsu-kun")
    assert [t["target"] for t in found["terms"]] == ["Sakuragicho"]
    assert found["jokes"][0]["note"] == "she says it a lot"
    assert found["notes"] == "A romantic comedy."
    assert found["summary"] == 'They meet. She says "a|b".'
    Knowledge.model_validate(found)  # can be kept as it is
    assert suggest.read_suggestions("nonsense")["characters"] == []


class FakeGemini:
    def __init__(self, reply=REPLY):
        self.reply, self.asked = reply, []

    def ask(self, instructions, text, max_output, patience=None):
        self.asked.append(text)
        return self.reply, {"tokens": 10, "dollars": 0.001, "half_price": True}

    def translate_page(self, entries, **request):
        self.asked.append(request)
        return {e["id"]: "Hello" for e in entries}, {"tokens": 1, "dollars": 0, "half_price": True}


@pytest.fixture
def read_chapter(workspace, read_state):
    """The page of the test chapter has been read; one more has not."""
    state = read_state()
    square = [{"x": x, "y": y} for x, y in ((50, 50), (150, 50), (150, 150), (50, 150))]
    first = state["pages"][0] | {
        "detected": True, "bubbles": [{"id": 1, "ja_text": "律くん", "en_text": "Rits!", "points": square}]
    }
    state["pages"] = [first, first | {"page_id": "page_02", "bubbles": [], "detected": False}]
    workspace.write_text(json.dumps(state), encoding="utf-8")
    return "/api/workspace/chapter_test"


def test_filling_in_waits_for_the_user(client, read_chapter, stub_model):
    gemini = stub_model("get_manga_translator", FakeGemini())
    seen = client.get(f"{read_chapter}/story/preview").json()
    assert (seen["pages"], seen["lines"], seen["unread"]) == (
        2, 1, [{"page_id": "2", "detected": False}]
    )
    assert 0 < seen["dollars"] < 0.02 and not gemini.asked

    assert client.post(f"{read_chapter}/story").json()["status"] == "success"
    assert gemini.asked == ["1|律くん"]
    series_id = client.get(read_chapter).json()["workspace"]["series_id"]
    assert series_store.knowledge(series_id)["characters"] == []  # nothing is added by itself
    url = f"/api/series/{series_id}/suggestions"
    (waiting,) = client.get(url).json()["suggestions"]
    assert waiting["workspace_id"] == "chapter_test" and waiting["chapter"] == "Test"
    assert waiting["summary"].startswith("They meet") and len(waiting["story"]["characters"]) == 2
    assert client.delete(f"{url}/chapter_test").status_code == 200
    assert client.get(url).json()["suggestions"] == []


def test_a_useless_reply_or_an_unread_chapter_adds_nothing(client, read_chapter, stub_model, workspace):
    stub_model("get_manga_translator", FakeGemini("Sorry, no."))
    response = client.post(f"{read_chapter}/story")
    assert response.status_code == 500 and "could not be read" in response.json()["detail"]
    series_id = client.get(read_chapter).json()["workspace"]["series_id"]
    assert client.get(f"/api/series/{series_id}/suggestions").json()["suggestions"] == []
    state = json.loads(workspace.read_text(encoding="utf-8"))
    state["pages"][0]["bubbles"] = []
    workspace.write_text(json.dumps(state), encoding="utf-8")
    assert client.post(f"{read_chapter}/story").status_code == 400


def test_a_page_is_translated_with_the_story_but_effects_are_not(client, read_chapter, stub_model, workspace):
    gemini = stub_model("get_manga_translator", FakeGemini())
    state = json.loads(workspace.read_text(encoding="utf-8"))
    second = state["pages"][1]
    second["detected"] = True
    second["bubbles"] = [state["pages"][0]["bubbles"][0] | {"en_text": ""}]
    workspace.write_text(json.dumps(state), encoding="utf-8")
    series_id = client.get(read_chapter).json()["workspace"]["series_id"]
    client.put(f"/api/series/{series_id}/knowledge", json={"characters": [RITSU]})
    client.patch(read_chapter, json={"summary": "They meet."})

    preview = client.get(f"{read_chapter}/page/2/translate/preview").json()["request"]
    client.post(f"{read_chapter}/page/2/translate")
    sent = "\n".join(gemini.asked[0]["background"])
    assert "Ritsu (律)" in sent and "They meet." in sent and "Just before this page: Rits!" in sent
    assert sent in preview["instructions"]

    state = json.loads(workspace.read_text(encoding="utf-8"))
    state["pages"][1]["bubbles"][0] |= {"is_sfx": True, "en_text": "", "ja_text": "ドン"}
    workspace.write_text(json.dumps(state), encoding="utf-8")
    client.post(f"{read_chapter}/page/2/translate")
    assert gemini.asked[1]["background"] == []

"""What is sent to Gemini, and above all what is not."""

import pytest

from translation import plan

HOW = "gemini-helium with image"


def bubble(id, ja, en="", at=(100, 100), sfx=False):
    x, y = at
    points = [{"x": x - 20, "y": y - 20}, {"x": x + 20, "y": y + 20}]
    return {"id": id, "ja_text": ja, "en_text": en, "points": points, "is_sfx": sfx}


def asked(bubbles, answers=(), how=HOW, with_image=True, **options):
    result = plan.make_plan(bubbles, list(answers), how, with_image, **options)
    return [b["id"] for b in result.ask], result.free, result.already


def test_only_untranslated_bubbles_are_sent():
    bubbles = [bubble(1, "竜児", "typed by hand"), bubble(2, "大河")]
    assert asked(bubbles) == ([2], {}, 1)
    assert asked(bubbles, again=True) == ([1, 2], {}, 0)
    assert asked(bubbles, only=1) == ([1], {}, 0)
    assert asked(bubbles, only=2) == ([2], {}, 0)


def test_an_answer_is_used_again_after_undo_or_a_new_detection():
    answers = plan.remember([], [bubble(1, "竜児")], {1: "Ryuuji"}, HOW)
    assert asked([bubble(7, "竜児", at=(105, 98))], answers) == ([], {7: "Ryuuji"}, 0)
    # The same words elsewhere may mean something else, and so may other words here.
    assert asked([bubble(7, "竜児", at=(400, 98))], answers)[0] == [7]
    assert asked([bubble(7, "大河")], answers)[0] == [7]


def test_corrected_japanese_is_sent_unless_the_english_was_edited():
    answers = plan.remember([], [bubble(1, "竜児")], {1: "Ryuuji"}, HOW)
    assert asked([bubble(1, "大河", "Ryuuji")], answers)[0] == [1]
    assert asked([bubble(1, "大河", "Taiga, by hand")], answers) == ([], {}, 1)


def test_places_with_nothing_to_translate_are_not_sent_twice():
    first = [bubble(1, "ノ"), bubble(2, "竜児", at=(300, 300))]
    answers = plan.remember([], first, {1: ""}, HOW)  # 2 was skipped, so it is asked again
    assert asked(first, answers) == ([2], {}, 1)
    assert asked(first, answers, how="another model")[0] == [1, 2]
    assert asked(first, answers, only=1)[0] == [1]  # unless the user points at it


def test_one_bubble_without_english_uses_an_answer_that_is_there():
    answers = plan.remember([], [bubble(1, "竜児")], {1: "Ryuuji"}, HOW)
    assert asked([bubble(1, "竜児")], answers, only=1) == ([], {1: "Ryuuji"}, 0)


@pytest.mark.parametrize("ja, en", [
    ("．．．", "..."), ("…", "..."), ("・・・！", "...!"), ("！？", "!?"), ("！！", "!!"),
    ("ーーー", ""), ("竜児！", ""), ("", ""),
])
def test_punctuation_needs_no_request(ja, en):
    assert plan.punctuation_only(ja) == en


def test_a_sound_effect_read_as_punctuation_is_only_sent_with_the_page():
    dots = [bubble(1, "．．．", sfx=True)]
    assert asked(dots) == ([1], {}, 0)
    assert asked(dots, with_image=False) == ([], {1: "..."}, 0)


def test_unread_and_drawn_text_is_sent_only_where_gemini_can_help():
    drawn, unread = bubble(1, "．．．", sfx=True), bubble(2, "")
    assert asked([drawn, unread])[0] == [1, 2]
    assert asked([unread], with_image=False)[0] == []
    assert asked([bubble(3, "．．．")]) == ([], {3: "..."}, 0)


def test_new_answers_replace_old_ones():
    answers = plan.remember([], [bubble(1, "竜児")], {1: "old"}, HOW)
    answers = plan.remember(answers, [bubble(1, "竜児")], {1: "new"}, HOW)
    assert [a["en"] for a in answers] == ["new"]


def test_reading_order_follows_the_pages_of_a_spread():
    places = {1: (900, 100), 2: (700, 110), 3: (800, 800), 4: (300, 90), 5: (100, 120)}
    bubbles = [bubble(i, "あ", at=places[i]) for i in (5, 3, 1, 4, 2)]
    assert [b["id"] for b in plan.reading_order(bubbles, 1000, 900)] == [1, 2, 3, 4, 5]
    assert [b["id"] for b in plan.reading_order(bubbles, 1000, 1500)] == [1, 2, 4, 5, 3]


def test_part_of_a_page_goes_with_its_neighbours():
    ordered = [bubble(i, f"文{i}", f"line {i}") for i in range(1, 9)]
    ordered[5]["en_text"] = ""
    ordered[4]["ja_text"] = "．．．"
    assert [b["id"] for b in plan.context_for([ordered[5]], ordered)] == [4, 7]
    assert plan.context_for(ordered, ordered) == []


def test_only_glossary_terms_on_the_page_are_sent():
    glossary = [{"source": s, "target": s} for s in ("逢坂大河", "高須竜児", "櫛枝")]
    page = [bubble(1, "逢坂犬河さん")]  # partly misread
    assert [t["source"] for t in plan.terms_in(glossary, page)] == ["逢坂大河"]

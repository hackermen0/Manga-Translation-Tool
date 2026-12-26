import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from translation import settings, translate, usage
from translation.patience import Patience, Stopped
from translation.translate import (
    MangaTranslationEngine,
    TranslationError,
    build_input,
    build_instructions,
    preview,
    page_picture,
    read_answer,
)

KEY = "secret-key-that-must-not-leak"


def bubble(id=1, ja="竜児", box=(0, 0, 100, 100), **more):
    x1, y1, x2, y2 = box
    points = [{"x": x1, "y": y1}, {"x": x2, "y": y2}]
    return {"id": id, "ja_text": ja, "en_text": "", "points": points, **more}


class GeminiError(Exception):
    def __init__(self, code, text=""):
        super().__init__(f"{code} {text}")
        self.code = code


async def no_wait():
    pass


def engine_answering(monkeypatch, *answers, model="gemini-helium", half_price=False):
    """A translator whose Gemini gives these answers in turn, raising any that are errors."""
    answers = iter(answers)
    requests = []

    async def generate_content(**request):
        requests.append(request)
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        tokens = SimpleNamespace(
            prompt_token_count=1000, candidates_token_count=100, thoughts_token_count=None
        )
        return SimpleNamespace(text=answer, usage_metadata=tokens)

    engine = MangaTranslationEngine.__new__(MangaTranslationEngine)
    engine.model_name, engine.api_key, engine.requests = model, KEY, requests
    engine.half_price = half_price
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    engine._client = lambda connection: client
    monkeypatch.setattr(translate.asyncio, "sleep", lambda _: no_wait())
    monkeypatch.setattr(
        translate,
        "types",
        SimpleNamespace(
            GenerateContentConfig=lambda **config: config,
            ThinkingConfig=lambda **config: config,
            HttpOptions=lambda **config: config,
            Part=SimpleNamespace(from_bytes=lambda **part: part),
        ),
    )
    return engine


def test_only_the_instructions_a_page_needs_are_sent():
    everything = build_instructions(True, True, True, [{"source": "竜児", "target": "Ryuuji"}])
    assert "竜児 = Ryuuji" in everything and "BA-DUMP" in everything and '"done"' in everything
    plain = build_instructions(False, False, False, [])
    for extra in ("image", "BA-DUMP", "done", "Always translate"):
        assert extra not in plain
    assert len(plain) < len(everything) / 2


def test_input_is_one_short_line_per_entry():
    entries = [
        bubble(1, "え？\nなに", (100, 200, 300, 600)),
        bubble(2, "a|b", (0, 0, 9999, 5), is_sfx=True),
    ]
    done = [bubble(3) | {"en_text": "Ryuuji"}]
    assert build_input(entries, done, None) == "done|竜児|Ryuuji\n1|bubble|え？ なに\n2|art|a｜b"
    with_boxes = build_input(entries, [], (0, 0, 1000, 2000)).splitlines()
    assert with_boxes[0] == "1|100 100 300 300|bubble|え？ なに"
    assert with_boxes[1].startswith("2|0 0 2 1000|art|")


def test_answers_are_read_line_by_line():
    reply = "Here you go:\n1|Hello|there\n 2 | \n3|10 20 30 40|art|BOOM\n9|not asked for\n4 broken"
    assert read_answer(reply, {1, 2, 3, 4}) == {1: "Hello|there", 2: "", 3: "BOOM"}


@pytest.mark.parametrize("answer, message", [
    (GeminiError(400, "INVALID_ARGUMENT API_KEY_INVALID"), "did not accept the API key"),
    (GeminiError(429, "RESOURCE_EXHAUSTED"), "usage limit"),
    (GeminiError(429, "RESOURCE_EXHAUSTED quota limit: 0"), "needs billing"),
    (GeminiError(400, "FAILED_PRECONDITION enable billing"), "needs billing"),
    (GeminiError(403, "PERMISSION_DENIED"), "not allowed"),
    (GeminiError(404, "NOT_FOUND"), "no model with that name"),
    (TimeoutError("The read operation timed out"), "too long"),
    ("", "could not be read"),
    ("Sorry, I cannot do that.", "could not be read"),
])
def test_a_failed_translation_is_reported_and_not_sent_again(monkeypatch, answer, message):
    engine = engine_answering(monkeypatch, answer)
    with pytest.raises(TranslationError, match=message):
        engine.translate_page([bubble()])
    assert len(engine.requests) == 1


def test_a_busy_server_is_tried_again_before_giving_up(monkeypatch):
    busy = GeminiError(503, "UNAVAILABLE")
    engine = engine_answering(monkeypatch, busy, busy, "1|Ryuuji")
    assert engine.translate_page([bubble()])[0] == {1: "Ryuuji"}
    with pytest.raises(TranslationError, match="overloaded"):
        engine_answering(monkeypatch, *[busy] * 5).translate_page([bubble()])
    # Never moved to full price without asking.
    engine = engine_answering(monkeypatch, *[busy] * 6, half_price=True)
    with pytest.raises(TranslationError, match="half-price"):
        engine.translate_page([bubble()])
    assert all(r["config"]["service_tier"] == "flex" for r in engine.requests)


def test_all_attempts_share_one_time_limit(monkeypatch):
    clock = SimpleNamespace(now=0.0)
    monkeypatch.setattr(translate, "time", SimpleNamespace(monotonic=lambda: clock.now))
    engine = engine_answering(monkeypatch, *[GeminiError(503)] * 6, half_price=True)
    ask = engine._ask

    async def ask_slowly(*args, **kwargs):
        clock.now += 400
        return await ask(*args, **kwargs)

    engine._ask = ask_slowly
    with pytest.raises(TranslationError, match="half-price"):
        engine.translate_page([bubble()])
    limits = [r["config"]["http_options"]["timeout"] for r in engine.requests]
    assert limits == [900_000, 500_000, 100_000]


@pytest.fixture
def slow_google(monkeypatch):
    """A real server at the address of Google, that answers only full-price requests."""
    asked, hung_up = [], []

    class Google(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            asked.append((body.get("serviceTier"), self.headers["X-Server-Timeout"]))
            if body.get("serviceTier"):
                self.connection.settimeout(10)
                hung_up.append(self.connection.recv(1) == b"")
                return
            parts = {"content": {"parts": [{"text": "1|Ryuuji"}]}}
            reply = json.dumps({"candidates": [parts]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Google)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    yield SimpleNamespace(asked=asked, hung_up=hung_up)
    server.shutdown()
    server.server_close()


def when(condition, action):
    def watch():
        while not condition():
            time.sleep(0.01)
        action()

    threading.Thread(target=watch, daemon=True).start()


def wait_until(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end
        time.sleep(0.01)


def test_a_half_price_wait_can_be_stopped(slow_google):
    patience = Patience()
    when(lambda: slow_google.asked, patience.stop)
    with pytest.raises(Stopped):
        MangaTranslationEngine(KEY, "gemini-helium", True).translate_page(
            [bubble()], patience=patience
        )
    wait_until(lambda: slow_google.hung_up == [True])
    assert len(slow_google.asked) == 1


def test_a_half_price_wait_can_be_ended_by_paying_full_price(slow_google):
    patience = Patience()
    patience.use_full_price()  # nothing is waited for yet, so this does nothing
    when(lambda: slow_google.asked, patience.use_full_price)
    texts, spent = MangaTranslationEngine(KEY, "gemini-helium", True).translate_page(
        [bubble()], patience=patience
    )
    assert texts == {1: "Ryuuji"} and spent["half_price"] is False
    assert slow_google.asked == [("flex", "900"), (None, "180")]
    wait_until(lambda: slow_google.hung_up == [True])


def test_the_key_is_taken_out_of_errors_and_logs(monkeypatch, capsys):
    engine = engine_answering(monkeypatch, *[GeminiError(418, f"bad header {KEY}")] * 2)
    for action in (engine.check, lambda: engine.translate_page([bubble()])):
        with pytest.raises(TranslationError) as failure:
            action()
        assert KEY not in str(failure.value) and "[API key]" in str(failure.value)
    assert KEY not in capsys.readouterr().out


def test_requests_use_the_least_thinking_and_have_a_limit(monkeypatch):
    engine = engine_answering(monkeypatch, "1|Ryuuji")
    engine.translate_page([bubble()])
    config = engine.requests[0]["config"]
    assert config["thinking_config"] == {"thinking_level": "minimal"}
    assert config["max_output_tokens"] < 500

    engine = engine_answering(monkeypatch, "1|Ryuuji")
    engine.translate_page([bubble()], careful=True)
    assert engine.requests[0]["config"]["thinking_config"] == {"thinking_level": "low"}


def test_unknown_models_fall_back_until_they_accept_the_request(monkeypatch):
    engine = engine_answering(
        monkeypatch,
        GeminiError(400, "Thinking level MINIMAL is not supported for this model."),
        GeminiError(400, "Thinking is not supported for this model."),
        GeminiError(400, "service_tier flex is not supported."),
        "1|Ryuuji",
        model="gemini-something", half_price=True,
    )
    texts, spent = engine.translate_page([bubble()])
    assert texts == {1: "Ryuuji"}
    assert spent == {"tokens": 1100, "dollars": None, "half_price": False}
    levels = [r["config"].get("thinking_config", {}).get("thinking_level") for r in engine.requests]
    assert levels == ["minimal", "low", None, None]


def test_spending_is_counted_even_if_the_reply_is_useless(monkeypatch):
    engine = engine_answering(monkeypatch, "1|Ryuuji", "nonsense", half_price=True)
    _, spent = engine.translate_page([bubble()])
    assert spent["dollars"] == pytest.approx((1000 * 1.50 + 100 * 7.50) / 1e6 / 2)
    with pytest.raises(TranslationError):
        engine.translate_page([bubble()])
    month = usage.this_month()
    assert (month["requests"], month["tokens"]) == (2, 2200)
    assert month["dollars"] == pytest.approx(2 * spent["dollars"])


@pytest.fixture
def make_page(tmp_path):
    def make(width, height, name="page.png"):
        path = tmp_path / name
        cv2.imwrite(str(path), np.zeros((height, width, 3), np.uint8))
        return path

    return make


def test_the_page_image_goes_along_only_when_given(monkeypatch, make_page):
    page = make_page(700, 1000)
    engine = engine_answering(monkeypatch, "1|a", "1|a")
    whole = [bubble(1, box=(10, 10, 690, 990))]
    engine.translate_page(whole)
    engine.translate_page(whole, image_path=page)
    without, with_image = engine.requests
    assert isinstance(without["contents"], str)
    assert "media_resolution" not in without["config"]
    assert with_image["contents"][0] == {"data": page.read_bytes(), "mime_type": "image/png"}
    assert with_image["config"]["media_resolution"] == "MEDIA_RESOLUTION_MEDIUM"


@pytest.mark.parametrize("size, box, detail", [
    ((700, 1000), (10, 10, 690, 990), "MEDIUM"),  # one page
    ((1400, 1000), (10, 10, 1390, 990), "HIGH"),  # a two-page spread
    ((1400, 1000), (300, 300, 400, 400), "LOW"),  # a single bubble
    ((700, 5000), (10, 10, 690, 4990), "HIGH"),  # a webtoon strip
])
def test_detail_follows_how_much_of_the_page_is_needed(make_page, size, box, detail):
    assert page_picture(make_page(*size), [bubble(box=box)])[3] == detail


def test_only_the_needed_part_of_the_page_is_sent(make_page):
    data, mime, view, _ = page_picture(make_page(700, 1000), [bubble(box=(300, 400, 400, 500))])
    assert view == (180, 280, 340, 340) and mime == "image/jpeg"
    assert cv2.imdecode(np.frombuffer(data, np.uint8), 1).shape == (340, 340, 3)
    assert build_input([bubble(box=(180, 280, 520, 620))], [], view) == "1|0 0 1000 1000|bubble|竜児"


def test_unusual_pages_are_sent_as_jpeg_at_the_same_size(make_page):
    page = make_page(700, 1000, "page.bmp")
    data, mime, view, _ = page_picture(page, [bubble(box=(0, 0, 700, 1000))])
    assert mime == "image/jpeg" and view == (0, 0, 700, 1000)
    assert cv2.imdecode(np.frombuffer(data, np.uint8), 1).shape == (1000, 700, 3)


@pytest.mark.parametrize("with_image", [False, True])
def test_the_preview_is_exactly_what_is_sent(monkeypatch, make_page, with_image):
    engine = engine_answering(monkeypatch, "1|Ryuuji")
    page = make_page(1000, 1400) if with_image else None
    done = [bubble(2, "大河") | {"en_text": "Taiga"}]
    terms = [{"source": "竜児", "target": "Ryuuji"}]
    engine.translate_page([bubble()], glossary=terms, image_path=page, context=done)
    seen = preview([bubble()], terms, page, done)
    sent = engine.requests[0]
    contents = sent["contents"]
    assert seen["text"] == (contents[-1] if with_image else contents)
    assert seen["instructions"] == sent["config"]["system_instruction"]
    assert seen["tokens_in"] > (280 if with_image else 50)

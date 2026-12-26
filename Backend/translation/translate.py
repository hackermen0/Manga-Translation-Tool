"""Translates manga text with Google Gemini, using as few tokens as gives a good result.

Output tokens cost several times more than input, and thinking counts as output. So
Gemini is asked for the English only, one short line per entry, with thinking turned down.
"""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Any

from . import settings, usage
from .patience import FullPriceWanted, Patience, Stopped
from .plan import box_of

try:
    import httpx
    from google import genai
    from google.genai import types
except ImportError:
    httpx = None
    genai = None
    types = None

# How long a page may take, with all its attempts together. Google aims to answer half-price
# requests within 15 minutes, and giving up sooner could mean paying for an answer nobody gets.
PATIENCE_SECONDS = 180
HALF_PRICE_PATIENCE_SECONDS = 900
# With less time left than this, a busy Google is not asked again.
SHORTEST_ATTEMPT_SECONDS = 60
BUSY_DELAYS = (3, 6, 12, 24)
HALF_PRICE_BUSY_DELAYS = (5, 10, 20, 40, 60)
IMAGE_TOKENS = {"HIGH": 1120, "MEDIUM": 560, "LOW": 280}
MAX_IMAGE_BYTES = 10_000_000
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


class TranslationError(Exception):
    """A failed translation, with a message meant for the user."""


def build_instructions(
    has_image: bool,
    has_art: bool,
    has_context: bool,
    terms: list[dict[str, str]],
    background: list[str] | None = None,
) -> str:
    """The instructions, with only the parts that this page needs."""
    lines = ["You translate manga from Japanese into natural, concise English for lettering."]
    if has_image:
        lines += [
            "The image is the page.",
            "Each input line is: id|box|type|text",
            "- box: where the entry is on the image, as ymin xmin ymax xmax from 0 to 1000.",
            "- text: the Japanese as read by OCR. It is often wrong, so read the lettering in the "
            "box yourself and translate what is printed there.",
        ]
    else:
        lines += [
            "Each input line is: id|type|text",
            "- text: the Japanese as read by OCR. It may be wrong; if it makes no sense, choose "
            "the meaning that fits the lines around it.",
        ]
    if has_art:
        lines.append(
            '- type "art" is lettering in the artwork. For a sound effect, give the one short sound '
            "or action word an English comic would letter there: ビクッ is FLINCH, ドキドキ is "
            "BA-DUMP, じーっ is STARE. Translate thoughts, asides and captions in full."
        )
    if has_context:
        lines.append('- Lines starting with "done" are already translated. Only use them as context.')
    if has_image:
        lines.append("Use the picture to see who is speaking and what a sound effect describes.")
    lines.append("Keep each character's voice. A sentence may continue in the next entry.")
    lines += background or []
    if terms:
        noted = [f" ({t['note'].strip()})" if t.get("note", "").strip() else "" for t in terms]
        lines.append(
            "Always translate: "
            + "; ".join(f"{t['source']} = {t['target']}{note}" for t, note in zip(terms, noted))
        )
    lines.append("Reply with one line per entry and nothing else: id|English")
    return "\n".join(lines)


def build_input(
    entries: list[dict], context: list[dict], view: tuple[int, int, int, int] | None
) -> str:
    """One line per entry. `view` is the part of the page in the image, as x, y, width, height."""

    def clean(text: str | None) -> str:
        return re.sub(r"\s+", " ", text or "").replace("|", "｜").strip()

    lines = [f"done|{clean(b.get('ja_text'))}|{clean(b.get('en_text'))}" for b in context]
    for entry in entries:
        fields = [str(entry["id"])]
        if view:
            left, top, width, height = view
            x1, y1, x2, y2 = box_of(entry)
            fields.append(" ".join(
                str(min(1000, max(0, round(value))))
                for value in (
                    (y1 - top) / height * 1000, (x1 - left) / width * 1000,
                    (y2 - top) / height * 1000, (x2 - left) / width * 1000,
                )
            ))
        fields += ["art" if entry.get("is_sfx") else "bubble", clean(entry.get("ja_text"))]
        lines.append("|".join(fields))
    return "\n".join(lines)


def write_request(
    entries: list[dict],
    terms: list[dict[str, str]],
    context: list[dict],
    view: tuple[int, int, int, int] | None,
    background: list[str] | None = None,
) -> tuple[str, str]:
    """All the text that is sent: the instructions and the input."""
    instructions = build_instructions(
        has_image=view is not None,
        has_art=any(e.get("is_sfx") for e in entries),
        has_context=bool(context),
        terms=terms,
        background=background,
    )
    return instructions, build_input(entries, context, view)


def read_answer(text: str, wanted: set[int]) -> dict[int, str]:
    """The English by bubble id. Reads line by line, so one bad line never spoils the rest."""
    texts = {}
    for line in text.splitlines():
        # Some models repeat the box and type first.
        match = re.match(r"\s*(\d+)\s*\|(?:[\d ]+\|)?(?:(?:art|bubble)\|)?(.*)", line)
        if match and int(match[1]) in wanted:
            texts[int(match[1])] = match[2].strip()
    return texts


def page_picture(path: Path, entries: list[dict]) -> tuple[bytes, str, tuple[int, int, int, int], str]:
    """
    The part of the page around the entries: its bytes, type, place on the page and the detail
    to view it in. Gemini charges by detail, not size: 1,120 tokens for high, 560 for medium
    and 280 for low. One page is readable at medium, and a two-page spread needs high.
    """
    import cv2
    import numpy as np

    data = path.read_bytes()
    page = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if page is None:
        raise TranslationError("The page image could not be read.")
    height, width = page.shape[:2]
    boxes = [box_of(e) for e in entries]
    margin = round(height * 0.12)  # enough to see who is speaking
    left = max(0, min(b[0] for b in boxes) - margin)
    top = max(0, min(b[1] for b in boxes) - margin)
    right = min(width, max(b[2] for b in boxes) + margin)
    bottom = min(height, max(b[3] for b in boxes) + margin)
    if (right - left) * (bottom - top) > 0.7 * width * height:
        left, top, right, bottom = 0, 0, width, height

    single = width / 2 if width > height else width
    pages = (right - left) * (bottom - top) / (single * min(height, 1.5 * single))
    detail = "HIGH" if pages > 1.3 else "MEDIUM" if pages > 0.35 else "LOW"

    view = (left, top, right - left, bottom - top)
    mime = IMAGE_TYPES.get(path.suffix.lower())
    if view == (0, 0, width, height) and mime and len(data) <= MAX_IMAGE_BYTES:
        return data, mime, view, detail
    part = cv2.imencode(".jpg", page[top:bottom, left:right], [cv2.IMWRITE_JPEG_QUALITY, 92])[1]
    return part.tobytes(), "image/jpeg", view, detail


def explain_failure(error: Exception, half_price: bool = False) -> str:
    """Say in plain words why Gemini could not translate, and what to do about it."""
    details = str(error)
    code = getattr(error, "code", None)
    if code == 401 or "API_KEY_INVALID" in details or "API key not valid" in details:
        return "Gemini did not accept the API key. Check it in Settings > Translation."
    if code == 429 and "limit: 0" in details or code in (400, 403) and "billing" in details.lower():
        return (
            "This model needs billing set up for your API key. Set it up in Google AI Studio, "
            "or choose a model with a free tier in Settings > Translation."
        )
    if code == 403:
        return "This API key is not allowed to use the chosen model. Try another in Settings > Translation."
    if code == 404:
        return "Google has no model with that name. Choose another in Settings > Translation."
    if code == 429:
        return (
            "This API key has reached its Gemini usage limit. Wait a while and try again, "
            "or check the key's limits and billing in Google AI Studio."
        )
    if is_busy(error) and half_price:
        return (
            "Google has no room for half-price requests right now. Try again later, or turn off "
            "half price in Settings > Translation."
        )
    if is_busy(error):
        return "Gemini is overloaded right now. Try again in a few minutes."
    slow = code == 504 or "timed out" in details.lower() or "timeout" in type(error).__name__.lower()
    if slow and half_price:
        return (
            "Google did not get to this half-price request in time. Try again later, or turn "
            "off half price in Settings > Translation."
        )
    if slow:
        return "Gemini took too long to answer. Try again."
    return details


def is_busy(error: Exception) -> bool:
    details = str(error)
    return (
        getattr(error, "code", None) == 503
        or "high demand" in details.lower()
        or "UNAVAILABLE" in details
    )


def preview(
    entries: list[dict],
    glossary: list[dict[str, str]],
    image_path: Path | None,
    context: list[dict],
    background: list[str] | None = None,
) -> dict:
    """What translate_page would send for the same arguments, and about how many tokens it takes."""
    view, picture_tokens = None, 0
    if image_path:
        _, _, view, detail = page_picture(image_path, entries)
        picture_tokens = IMAGE_TOKENS[detail]
    instructions, text = write_request(entries, glossary, context, view, background)
    japanese = "".join(e.get("ja_text") or "" for e in entries)
    return {
        "instructions": instructions,
        "text": text,
        "tokens_in": picture_tokens + estimate_tokens(instructions) + estimate_tokens(text),
        "tokens_out": round(5 * len(entries) + 0.6 * len(japanese)),
    }


def estimate_tokens(text: str) -> int:
    """Fitted to what Gemini counted for pages of a real chapter, within 10%."""
    signs = sum(c.isdigit() or c == "|" for c in text)
    japanese = sum(not c.isascii() for c in text)
    return round(signs + 0.8 * japanese + (len(text) - signs - japanese) / 4.2)


class MangaTranslationEngine:
    def __init__(self, api_key: str, model_name: str, half_price: bool = False):
        if genai is None or types is None:
            raise ImportError(
                "google-genai is required. Please run: pip install google-genai"
            )
        if not api_key:
            raise TranslationError("Add a Gemini API key in Settings > Translation first.")

        self.api_key = api_key
        self.model_name = model_name
        self.half_price = half_price

    def _client(self, connection: Any) -> Any:
        # Left to choose, the library uses a connection that sends a request again by itself
        # when it is lost, and that could be paid for twice.
        options = types.HttpOptions(httpx_async_client=connection)
        return genai.Client(api_key=self.api_key, http_options=options).aio

    def _run(self, request: Any) -> tuple[str, dict]:
        async def connected() -> tuple[str, dict]:
            async with httpx.AsyncClient() as connection:
                self.client = self._client(connection)
                return await request

        return asyncio.run(connected())

    async def _ask(
        self, contents: Any, max_output: int, half_price: bool, patience: Patience,
        seconds: float, detail: str | None = None, careful: bool = False, **config: Any,
    ) -> tuple[str, dict]:
        """
        Send one request and return the reply and what it cost. Refused requests are free, so
        a setting the model does not know is dropped and the request sent again.
        """
        options: dict[str, Any]
        model = settings.find_model(self.model_name)
        thinking = ["low"] if careful else [model["thinking"]] if model else ["minimal", "low"]
        while True:
            # Google is told about the time limit too, and stops working when it has passed.
            options = {**config, "http_options": types.HttpOptions(timeout=int(seconds * 1000))}
            if thinking:
                options["thinking_config"] = types.ThinkingConfig(thinking_level=thinking[0])
            if detail:
                options["media_resolution"] = f"MEDIA_RESOLUTION_{detail}"
            if half_price:
                options["service_tier"] = "flex"
            # A limit, so a reply that goes wrong cannot run up a bill.
            room_to_think = 0 if thinking[:1] == ["minimal"] else 4000
            patience.half_price = half_price
            try:
                response = await patience.wait(
                    lambda: self.client.models.generate_content(
                        model=self.model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            max_output_tokens=max_output + room_to_think, **options
                        ),
                    ),
                    seconds,
                )
                break
            except Exception as e:
                code, details = getattr(e, "code", None), str(e).lower()
                if code == 400 and "thinking" in details and thinking:
                    thinking = thinking[1:]
                elif code == 400 and "resolution" in details and detail:
                    detail = None
                elif half_price and (
                    code == 429 and "limit: 0" in details
                    or code in (400, 403, 404) and re.search(r"\bflex\b|service.?tier", details)
                ):
                    half_price = False  # free keys and some models have no half-price service
                else:
                    raise
        count = response.usage_metadata
        spent = usage.record(
            self.model_name,
            (count.prompt_token_count or 0) if count else 0,
            (count.candidates_token_count or 0) + (count.thoughts_token_count or 0) if count else 0,
            half_price,
        )
        return response.text or "", spent

    def _failure(self, error: Exception, half_price: bool = False) -> TranslationError:
        """The error to show, with the key taken out in case it was quoted back."""
        print(f"Gemini request failed: {str(error).replace(self.api_key, '[API key]')}")
        if isinstance(error, TranslationError):
            return error
        return TranslationError(
            explain_failure(error, half_price).replace(self.api_key, "[API key]")
        )

    def check(self) -> None:
        """Raise TranslationError unless the key works with the chosen model. Costs about 10 tokens."""
        try:
            self._run(self._ask("Reply: OK", 16, False, Patience(), PATIENCE_SECONDS))
        except Exception as e:
            raise self._failure(e) from None

    def translate_page(
        self,
        entries: list[dict],
        glossary: list[dict[str, str]] | None = None,
        image_path: Path | None = None,
        context: list[dict] | None = None,
        background: list[str] | None = None,
        careful: bool = False,
        patience: Patience | None = None,
    ) -> tuple[dict[int, str], dict]:
        """
        Translate the entries, given in reading order. Returns the English by bubble id and what
        it cost. Entries Gemini skipped are missing; those with nothing to translate are ''.
        `background` is what story.py says about the page. `careful` allows some thinking, which costs more but gets difficult lines right.
        Through `patience` the user can stop this, which raises Stopped, or get a half-price
        page at full price after all.
        """
        context = context or []
        patience = patience or Patience()
        try:
            picture, view, detail = [], None, None
            if image_path:
                data, mime, view, detail = page_picture(image_path, entries)
                picture = [types.Part.from_bytes(data=data, mime_type=mime)]
            instructions, text = write_request(
                entries, glossary or [], context, view, background
            )
            contents: Any = [*picture, text] if picture else text
            length = sum(len(e.get("ja_text") or "") for e in entries)
            reply, spent = self._run(
                self._ask_until_answered(
                    patience,
                    contents=contents,
                    max_output=300 + 60 * len(entries) + 3 * length,
                    detail=detail,
                    careful=careful,
                    system_instruction=instructions,
                )
            )
            texts = read_answer(reply, {e["id"] for e in entries})
            if not texts:
                raise TranslationError("Gemini sent back a reply that could not be read. Try again.")
            return texts, spent
        except Stopped:
            raise
        except Exception as e:
            raise self._failure(e, patience.half_price) from None

    def ask(
        self, instructions: str, text: str, max_output: int, patience: Patience | None = None
    ) -> tuple[str, dict]:
        """One question that needs some thinking. Returns the reply and what it cost."""
        patience = patience or Patience()
        try:
            return self._run(
                self._ask_until_answered(
                    patience,
                    contents=text,
                    max_output=max_output,
                    careful=True,
                    system_instruction=instructions,
                )
            )
        except Stopped:
            raise
        except Exception as e:
            raise self._failure(e, patience.half_price) from None

    async def _ask_until_answered(self, patience: Patience, **request: Any) -> tuple[str, dict]:
        """Ask again while Google is busy, until the time for this page is up."""
        while True:
            delays = list(HALF_PRICE_BUSY_DELAYS if self.half_price else BUSY_DELAYS)
            end = time.monotonic() + (
                HALF_PRICE_PATIENCE_SECONDS if self.half_price else PATIENCE_SECONDS
            )
            try:
                while True:
                    try:
                        return await self._ask(
                            **request,
                            half_price=self.half_price,
                            patience=patience,
                            seconds=end - time.monotonic(),
                        )
                    except Exception as e:
                        if not is_busy(e) or not delays:
                            raise
                        delay = delays.pop(0)
                        if end - time.monotonic() - delay < SHORTEST_ATTEMPT_SECONDS:
                            raise
                    print(f"Gemini is busy. Trying again in {delay}s...")
                    await patience.wait(lambda: asyncio.sleep(delay), delay + 5)
            except FullPriceWanted:
                self.half_price = False

"""Read Japanese text with MangaOCR's model, converted to ONNX.

Gives the same text as the manga-ocr package, which needs PyTorch. One part of
the model looks at the picture; the other writes the text letter by letter, and
the four likeliest beginnings are followed until four texts are finished.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from PIL import Image

from onnx_session import open_model

SIDE = 224  # the model sees every picture as a square of this size
START, END = 2, 3
SPECIAL = 5  # the first letters of the vocabulary are marks such as START and END
BEAMS = 4
MOST_LETTERS = 300
LAYERS, HEADS, HEAD_SIZE = 2, 12, 64
IMPOSSIBLE = -1e9


class JapaneseReader:
    def __init__(self, looker: str | Path, writer: str | Path, vocabulary: str | Path):
        self.looker = open_model(looker)
        self.writer = open_model(writer)
        self.letters = Path(vocabulary).read_text(encoding="utf-8").split("\n")

    def __call__(self, image: Image.Image) -> str:
        square = image.convert("L").resize((SIDE, SIDE), Image.Resampling.BILINEAR)
        pixels = np.asarray(square, np.float32) / 127.5 - 1
        picture = self.looker.run(None, {"pixels": np.stack([pixels] * 3)[None]})
        names = [output.name for output in self.looker.get_outputs()]
        found = self._write(dict(zip(names, picture)))
        return tidy("".join(self.letters[i].removeprefix("##") for i in found if i >= SPECIAL))

    def _write(self, picture: dict[str, np.ndarray]) -> list[int]:
        texts = [[START]] * BEAMS
        # All four begin the same, so only the first one counts at first.
        scores = np.array([0] + [IMPOSSIBLE] * (BEAMS - 1), np.float32)
        memory_names = [f"past_{kind}{i}" for i in range(LAYERS) for kind in ("key", "value")]
        memory = [np.zeros((BEAMS, HEADS, 0, HEAD_SIZE), np.float32)] * len(memory_names)
        finished: list[tuple[float, list[int]]] = []

        for length in range(1, MOST_LETTERS):
            logits, *memory = self.writer.run(
                None,
                {
                    "letters": np.array([[text[-1]] for text in texts], np.int64),
                    "position": np.array([[length - 1]], np.int64),
                    **picture,
                    **dict(zip(memory_names, memory)),
                },
            )
            chances = log_chances(logits)
            for text, row in zip(texts, chances):
                row[after_repeat(text)] = -np.inf

            totals = (chances + scores[:, None]).ravel()
            best = np.argpartition(-totals, 2 * BEAMS)[: 2 * BEAMS]
            best = best[np.argsort(-totals[best], kind="stable")]

            is_last = length == MOST_LETTERS - 1
            unfinished = []
            for rank, choice in enumerate(best):
                beam, letter = divmod(int(choice), chances.shape[1])
                if letter != END and not is_last:
                    unfinished.append((beam, letter, totals[choice]))
                elif rank < BEAMS:
                    # Longer texts add up more doubt, so the score allows for the length.
                    finished.append((totals[choice] / length**2, texts[beam] + [letter]))
            finished = sorted(finished, key=lambda one: -one[0])[:BEAMS]
            if is_last or len(finished) == BEAMS:
                break

            unfinished = unfinished[:BEAMS]
            texts = [texts[beam] + [letter] for beam, letter, _ in unfinished]
            scores = np.array([score for *_, score in unfinished], np.float32)
            memory = [part[[beam for beam, *_ in unfinished]] for part in memory]
        return finished[0][1]


def log_chances(logits: np.ndarray) -> np.ndarray:
    logits = logits - logits.max(axis=1, keepdims=True)
    return logits - np.log(np.exp(logits).sum(axis=1, keepdims=True))


def after_repeat(text: list[int]) -> list[int]:
    """Letters that would write the same three letters in a row a second time."""
    return [text[i + 2] for i in range(len(text) - 2) if text[i : i + 2] == text[-2:]]


def tidy(text: str) -> str:
    """The same clean-up as manga-ocr: no spaces, dots as "...", full-width letters."""
    import jaconv

    text = "".join(text.split()).replace("…", "...")
    text = re.sub("[・.]{2,}", lambda dots: "." * len(dots[0]), text)
    return jaconv.h2z(text, ascii=True, digit=True)

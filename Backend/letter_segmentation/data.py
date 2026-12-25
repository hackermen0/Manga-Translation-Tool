"""Training crops: an image, a rough region, and the letter pixels in that region."""

import json
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from pycocotools import mask as rle
from torch.utils.data import Dataset

SIZE = 512
IGNORE = 255  # pixels left out of the loss
POKE = 24  # px a letter may stick out of its region, as in inpainting/text_mask.py
GOLD_WEIGHT = 4.0  # how much more often lettering with a checked mask is shown
KANA = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホバビブベボドゴギグガザジズゾッャュョンーぁあいうかがきくけこさしすせそただちっつてとどなにぬねのはばひふぶへほまみむめもやゆよらりるれろわん！？…"


def load_index(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file]


@lru_cache(maxsize=8)
def read_image(path: str) -> np.ndarray:
    image = cv2.imread(path)
    if image is None:
        raise FileNotFoundError(path)
    return image


def to_input(image: np.ndarray, region: np.ndarray) -> np.ndarray:
    """The model's input: a BGR image and region mask as 4 x H x W floats."""
    planes = np.dstack([image, (region > 0).astype(np.uint8) * 255])
    return planes.transpose(2, 0, 1).astype(np.float32) / 255.0


class LetterCrops(Dataset):
    """Crops around lettering; with `augment`, varied and mixed with synthetic ones."""

    def __init__(self, pages, images: Path, augment: bool, fonts: Path | None = None):
        self.pages, self.images, self.augment = pages, Path(images), augment
        self.items = [
            (page, index)
            for page, record in enumerate(pages)
            for index, item in enumerate(record["letters"])
            if item["mask"] is not None
        ]
        self.fonts = sorted(p for p in Path(fonts).glob("*.[ot]t[cf]")) if fonts else []

    def weights(self) -> list[float]:
        """How often to draw each item: sound effects and checked ones more."""
        letters = [self.pages[page]["letters"][index] for page, index in self.items]
        kinds = {kind: max(1, sum(i["kind"] == kind for i in letters)) for kind in ("text", "sfx")}
        return [(GOLD_WEIGHT if i["gold"] else 1.0) / kinds[i["kind"]] for i in letters]

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, number: int):
        page, index = self.items[number]
        record = self.pages[page]
        item = record["letters"][index]
        # Seeded by the item when scoring, so every run sees the same crops.
        rng = np.random.default_rng(None if self.augment else number)
        source = read_image(str(self.images / record["file"]))
        scale = record.get("scale", 1.0)
        x, y, w, h = item["box"]
        centre = np.array([x + w / 2, y + h / 2])
        if self.augment:
            centre += rng.uniform(-SIZE / 5, SIZE / 5, 2) / scale

        window = crop_window(centre, source.shape, scale)
        image = take(source, window)
        target = np.zeros((SIZE, SIZE), np.uint8)
        busy = np.zeros((SIZE, SIZE), np.uint8)  # wherever any lettering is boxed
        # Those without a mask first, so they never hide one that has.
        for other in sorted(record["letters"], key=lambda letter: letter["mask"] is not None):
            draw_region(busy, other, window)
            if not touches(other["box"], window):
                continue
            if other["mask"] is None:
                draw_region(target, other, window, IGNORE)
            else:
                target[take(rle.decode(other["mask"]), window) > 0] = 1

        region = np.zeros((SIZE, SIZE), np.uint8)
        kind = rng.random() if self.augment else 1.0
        if kind < 0.1:
            # Artwork without lettering, so the model learns to mark nothing.
            place_empty_region(region, busy, rng)
        elif kind < 0.35 and self.fonts and place_empty_region(region, busy, rng):
            draw_lettering(image, target, region, self.fonts, rng)
        else:
            draw_region(region, item, window, 255, rng)

        # Only lettering in or poking out of the region is asked for.
        near = cv2.dilate(region, np.ones((2 * POKE + 1, 2 * POKE + 1), np.uint8))
        target[near == 0] = 0
        if self.augment:
            image, region, target = vary(image, region, target, rng)
        return to_input(image, region), target.astype(np.int64)


def crop_window(centre, shape, scale: float = 1.0) -> tuple[int, int, int]:
    """Left, top and side of a crop around `centre`, kept on the page where it fits.
    It is SIZE px wide once the page is scaled."""
    side = round(SIZE / scale)
    left, top = (int(round(value - side / 2)) for value in centre)
    height, width = shape[:2]
    return min(max(left, 0), max(width - side, 0)), min(max(top, 0), max(height - side, 0)), side


def take(array: np.ndarray, window) -> np.ndarray:
    """The crop, SIZE px wide. A mask has 1 on letters."""
    left, top, side = window
    part = array[top : top + side, left : left + side]
    bottom, right = side - part.shape[0], side - part.shape[1]
    colour = array.ndim == 3
    part = cv2.copyMakeBorder(
        part if colour else part * 255, 0, bottom, 0, right, cv2.BORDER_CONSTANT, value=(255,) * 3 if colour else 0
    )
    if side != SIZE:
        part = cv2.resize(part, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(part if colour else (part > 100).astype(np.uint8))


def touches(box, window) -> bool:
    x, y, w, h = box
    left, top, side = window
    return x < left + side and x + w > left and y < top + side and y + h > top


def draw_region(canvas, item, window, value: int = 255, rng=None) -> None:
    """Draw an item's outline or box; with `rng`, as roughly as a person might."""
    x, y, w, h = item["box"]
    shapes = item["outline"] or [[x, y, x + w, y, x + w, y + h, x, y + h]]
    for shape in shapes:
        points = (np.array(shape, np.float32).reshape(-1, 2) - window[:2]) * (SIZE / window[2])
        if rng is not None:
            middle = points.mean(axis=0)
            points = middle + (points - middle) * rng.uniform(0.95, 1.3)
            points += rng.normal(0, 4, points.shape)
        cv2.fillPoly(canvas, [points.round().astype(np.int32)], int(value))


def place_empty_region(region, busy, rng) -> bool:
    """Mark a box with no lettering in or near it, if one can be found."""
    for _ in range(20):
        w, h = rng.integers(60, 260, 2)
        x, y = rng.integers(0, SIZE - w), rng.integers(0, SIZE - h)
        if not busy[max(0, y - POKE) : y + h + POKE, max(0, x - POKE) : x + w + POKE].any():
            region[y : y + h, x : x + w] = 255
            return True
    return False


def draw_lettering(image, target, region, fonts, rng) -> None:
    """Letter the region of a crop in a random font and style, with an exact mask."""
    from PIL import Image, ImageDraw, ImageFont

    x, y, w, h = cv2.boundingRect(region)
    upright = h > w
    count = int(rng.integers(1, 6))
    size = int(np.clip(max(w, h) / count, 14, min(w, h)))
    font = ImageFont.truetype(str(rng.choice(fonts)), size)
    ink = int(rng.choice([0, 0, 0, 20, 255]))
    edge = 255 if ink < 128 else 0
    # Letters close to the tone behind them would be invisible without an edge.
    lost = abs(float(image[y : y + h, x : x + w].mean()) - ink) < 100
    stroke = int(rng.integers(2 if lost else 0, max(4, size // 10)))

    fill, both = Image.new("L", (SIZE, SIZE)), Image.new("L", (SIZE, SIZE))
    for number, letter in enumerate(rng.choice(list(KANA), count)):
        at = (x, y + number * size) if upright else (x + number * size, y)
        ImageDraw.Draw(fill).text(at, letter, 255, font)
        ImageDraw.Draw(both).text(at, letter, 255, font, stroke_width=stroke)
    turn = cv2.getRotationMatrix2D((x + w / 2, y + h / 2), rng.uniform(-25, 25), 1.0)
    turn[:, :2] += rng.uniform(-0.15, 0.15, (2, 2))
    turn[:, 2] += (x + w / 2, y + h / 2) - turn @ (x + w / 2, y + h / 2, 1)
    fill, both = (
        cv2.warpAffine(np.array(layer), turn, (SIZE, SIZE)).astype(np.float32)[..., None] / 255
        for layer in (fill, both)
    )
    if stroke and edge == 255 and not lost and rng.random() < 0.3:
        # Hollow letters: a black outline, with the art showing through.
        both, fill, edge = both - fill, np.zeros_like(fill), 0
    image[:] = image * (1 - both) + edge * both
    image[:] = image * (1 - fill) + ink * fill
    target[np.maximum(fill, both)[..., 0] > 0.3] = 1


def vary(image, region, target, rng):
    """Random scale, sharpness, contrast and JPEG noise. Letters stay upright."""
    scale = rng.uniform(0.7, 1.4)
    shift = (1 - scale) * SIZE / 2
    turn = np.array([[scale, 0, shift], [0, scale, shift]], np.float32)
    area = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    image = cv2.warpAffine(image, turn, (SIZE, SIZE), flags=area, borderValue=(255,) * 3)
    region = cv2.warpAffine(region, turn, (SIZE, SIZE), flags=cv2.INTER_NEAREST)
    target = cv2.warpAffine(target, turn, (SIZE, SIZE), flags=cv2.INTER_NEAREST)
    if rng.random() < 0.4:
        # As if enlarged from a small scan, which many pages people bring are.
        small = cv2.resize(image, None, fx=(f := rng.uniform(0.45, 0.9)), fy=f, interpolation=cv2.INTER_AREA)
        image = cv2.resize(small, (SIZE, SIZE), interpolation=cv2.INTER_CUBIC)
    if rng.random() < 0.5:
        # Most pages people bring are not in colour, but some training comics are.
        image = cv2.cvtColor(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    levels = image.astype(np.float32) * rng.uniform(0.8, 1.0) + rng.uniform(0, 40)
    image = np.clip(levels, 0, 255).astype(np.uint8)
    if rng.random() < 0.5:
        quality = int(rng.integers(40, 95))
        image = cv2.imdecode(
            cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])[1], cv2.IMREAD_COLOR
        )
    return image, region, target

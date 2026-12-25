"""Measure how cleanly lettering is erased, on the pages of saved workspaces.

    cd Backend
    python -m inpainting.evaluate                 # scores and before/after sheets
    python -m inpainting.evaluate --only scores   # just the numbers
    python -m inpainting.evaluate --rules         # without the letter-finding model

Workspaces are only read. Two checks are made:

scores  Lettering is drawn over random clean spots, erased again, and compared
        with the pixels that were really there.
sheets  Every saved region is erased, and each page is written to --output as
        original, letter mask and result, side by side.

The sheets hold the workspaces' artwork, so --output is ignored by git.
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

BACKEND = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(BACKEND), str(BACKEND / "Server")]

from services.page_eraser import erase_page, polygon_region  # noqa: E402

STYLES = ("solid", "outlined", "white")
SIZE = 100  # px, the box each test glyph is drawn in


def load_pages(workspaces: Path):
    """Yield (name, image, saved bubbles) for each page that has any."""
    for state_file in sorted(workspaces.glob("*/chapter_data.json")):
        state = json.loads(state_file.read_text(encoding="utf-8"))
        for page in state["pages"]:
            image = cv2.imread(
                str(state_file.parent / "original" / Path(page["original_url"]).name)
            )
            if image is not None and page["bubbles"]:
                yield f"{state_file.parent.name}_{page['page_id']}", image, page["bubbles"]


def regions_of(bubbles: list[dict], shape) -> list:
    regions = [
        polygon_region(
            [(p["x"], p["y"]) for p in b["points"]], shape, bool(b.get("is_sfx")), border_erosion=2
        )
        for b in bubbles
    ]
    return [region for region in regions if region is not None]


def draw_glyph(image: np.ndarray, x: int, y: int, stroke: int, style: str) -> np.ndarray:
    """Draw a katakana-like shape in the box at x, y; return the pixels it changed."""
    before = image.copy()

    def strokes(color, width):
        for start, end in [((20, 25), (80, 25)), ((22, 52), (76, 52)), ((52, 25), (38, 82))]:
            cv2.line(
                image,
                (x + start[0], y + start[1]),
                (x + end[0], y + end[1]),
                color,
                width,
                cv2.LINE_AA,
            )

    if style == "outlined":
        strokes((255, 255, 255), stroke + 6)
        strokes((0, 0, 0), stroke)
    elif style == "white":
        strokes((0, 0, 0), stroke + 5)
        strokes((255, 255, 255), stroke)
    else:
        strokes((0, 0, 0), stroke)
    return (image != before).any(axis=2)


def score(erase, pages, per_page: int = 3, seed: int = 7) -> dict:
    """Average scores per lettering style. `erase(page, polygon)` returns the page."""
    rng = np.random.default_rng(seed)
    results: dict[str, list] = {style: [] for style in STYLES}
    for _, image, bubbles in pages:
        height, width = image.shape[:2]
        taken = np.zeros((height, width), np.uint8)
        for region in regions_of(bubbles, image.shape):
            taken |= region.mask
        for index in range(per_page):
            for _ in range(50):
                x, y = int(rng.integers(5, width - SIZE - 5)), int(rng.integers(5, height - SIZE - 5))
                spot = np.s_[y : y + SIZE, x : x + SIZE]
                # Somewhere with artwork, and no lettering already.
                if not taken[spot].any() and image[spot].std() > 15:
                    break
            else:
                continue
            style = STYLES[index % len(STYLES)]
            page = image.copy()
            changed = draw_glyph(page, x, y, int(rng.integers(5, 14)), style)
            polygon = [(x + 8, y + 10), (x + 92, y + 10), (x + 92, y + 94), (x + 8, y + 94)]
            results[style].append(compare(image, page, erase(page, polygon), changed))
    return {
        style: np.mean(rows, axis=0).round(1).tolist() for style, rows in results.items() if rows
    }


def compare(truth, lettered, erased, changed) -> tuple:
    """Tone error, texture kept (%), lettering left (%), artwork harmed (px)."""
    gray, drawn, seen = (
        cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
        for image in (truth, lettered, erased)
    )

    def tone(image):
        return cv2.GaussianBlur(image, (0, 0), 4)

    texture = max(float((gray - tone(gray))[changed].std()), 1.0)
    clear = changed & (np.abs(drawn - gray) > 80)
    left = clear & (np.abs(seen - drawn) < 30)
    harmed = ~changed & (np.abs(seen - gray) > 40)
    return (
        float(np.abs(tone(seen) - tone(gray))[changed].mean()),
        100 * float((seen - tone(seen))[changed].std()) / texture,
        100 * float(left.sum()) / max(int(clear.sum()), 1),
        float(harmed.sum()),
    )


def sheet(image, regions, erased, find=None) -> np.ndarray:
    from inpainting.text_mask import letter_mask

    marked = image.copy()
    for region in regions:
        letters = letter_mask(image, region.mask, on_paper=not region.is_sfx, find=find) > 0
        color = np.array([255, 120, 0] if region.is_sfx else [0, 0, 255])
        marked[letters] = (0.3 * marked[letters] + 0.7 * color).astype(np.uint8)
        outline, _ = cv2.findContours(region.mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(marked, outline, -1, (0, 170, 0), 1)
    return np.hstack([image, marked, erased])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workspaces", type=Path, default=BACKEND / "Server" / "workspaces")
    parser.add_argument("--output", type=Path, default=BACKEND / "evaluation")
    parser.add_argument("--only", choices=("scores", "sheets"))
    parser.add_argument("--rules", action="store_true", help="leave the letter-finding model out")
    args = parser.parse_args()

    from dependencies import get_lama_session, get_letter_finder

    find = None if args.rules else get_letter_finder()
    print("Lettering is found by", "the model" if find else "rules")
    pages = list(load_pages(args.workspaces))
    if args.only != "sheets":

        def erase(page, polygon):
            region = polygon_region(polygon, page.shape, True)
            return erase_page(page, [region], get_lama_session, find)

        print(f"{'':10}{'tone error':>12}{'texture %':>12}{'left %':>10}{'harmed px':>12}")
        for style, values in score(erase, pages).items():
            print(f"{style:10}{values[0]:12}{values[1]:12}{values[2]:10}{values[3]:12}")
    if args.only != "scores":
        args.output.mkdir(parents=True, exist_ok=True)
        for name, image, bubbles in pages:
            regions = regions_of(bubbles, image.shape)
            erased = erase_page(image, regions, get_lama_session, find)
            cv2.imwrite(str(args.output / f"{name}.png"), sheet(image, regions, erased, find))
        print(f"Wrote {len(pages)} sheets to {args.output}")


if __name__ == "__main__":
    main()

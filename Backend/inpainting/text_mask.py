"""Finding the pixels of a piece of lettering inside the region drawn around it.

A trained model says where letters are, and rules complete those it only marked partly.
Without the model, or where it finds nothing, the rules decide. They look for:
- marks enclosed by plain paper, however thin, as in most speech bubbles;
- solid strokes, thicker than line art and screentone dots, over artwork;
- light shapes with ink all round, as white and hollow letters have;
- ink on a white patch of its own, as lettering set over screentone has;
- ink with a white rim that ends a few px out, as thin handwriting over art has.
Whatever runs on past the region is artwork.
"""

from collections.abc import Callable

import cv2
import numpy as np

CONTEXT = 48  # px read around the region, to see whether ink runs on past it
REACH = 6  # px around the region that count as inside it
POKE = 24  # px a letter that is mostly inside may stick out
GROW = 3  # px added around letters for soft edges and JPEG halos
MOSTLY_INSIDE = 0.65  # share of a shape that must lie in the region to be lettering
MAX_OUTLINE = 9  # px, the widest outline looked for around letters
NARROW_OUTLINE = 4  # px, wider ones have to end abruptly
ABRUPT = 0.35  # share of white lost within 2 px where an outline ends
STROKE_INSIDE = 0.85  # the same for solid strokes, which hair and clothes resemble
PATCH_WIDTH = 7  # px from ink that most of a white patch lies within
THIN_LEAST = 0.4  # thin letters that outweigh solid shapes, as a share of their area
RIM = 0.7  # share of the band around a letter that must be white to be a rim
RIM_WHITE = 215
RIM_ENDS = 0.7  # most white there may be further out
PAPER_TOLERANCE = 40  # how far a bubble's paper may stray from its colour
BARE_TOLERANCE = 20  # the same for artwork's bare paper, where tone is no paper
HALF_FOUND = 0.6  # share of a shape the model must have marked for the rest to be added


# Letters in and around a region, given a BGR page and the region as a page-sized mask.
Finder = Callable[[np.ndarray, np.ndarray], np.ndarray]


def letter_mask(
    image: np.ndarray, region: np.ndarray, on_paper: bool = False, find: Finder | None = None
) -> np.ndarray:
    """Mask (0/255) of the lettering in `region`, a page-sized mask, on a BGR page.

    `on_paper` says the region is a speech bubble, where marks on plain paper
    are taken for lettering even if the paper is only part of the region.
    `find` is the trained model, see letter_model.py.
    """
    full = np.zeros(region.shape, np.uint8)
    ys, xs = np.nonzero(region)
    if len(xs) == 0:
        return full
    window = np.s_[
        max(0, ys.min() - CONTEXT) : ys.max() + CONTEXT + 1,
        max(0, xs.min() - CONTEXT) : xs.max() + CONTEXT + 1,
    ]
    gray = cv2.cvtColor(image[window], cv2.COLOR_BGR2GRAY)
    inside = region[window] > 0
    reach = _dilate(inside, REACH)
    limit = _dilate(inside, POKE)

    marks, paper = _marks_on_paper(gray, inside, on_paper)
    dark, light = _split(gray, inside)
    strokes = _solid_shapes(gray, dark, inside, reach)
    if on_paper:
        strokes = _without_frame(strokes, inside)
        if marks.any():
            # Beside marks on paper, only strokes that touch the paper are text.
            strokes = _beside(strokes, paper)
    letters = strokes | _enclosed_light(light, dark, inside, reach)
    if not on_paper:
        thin = _thin_letters(gray, dark, inside, reach, letters.any())
        # Solid shapes are dark bits of art, not lettering, if they leave out most
        # of a fair amount of thin letters.
        if (thin & letters).sum() < 0.5 * thin.sum() and thin.sum() > THIN_LEAST * letters.sum():
            letters = thin
        letters |= _on_white_patch(light, dark, inside, reach)
    if find:
        found = _mostly_inside(find(image, region)[window], reach)
        if found.any():
            letters = _completed(found, letters | marks)
            marks = np.zeros_like(marks)
    if letters.any():
        letters |= _outline(gray, letters, dark)
    letters = _dilate(letters, _scaled(GROW, image)) if letters.any() else letters
    # Paper marks already include their soft edges.
    if marks.any():
        letters |= _dilate(marks, _scaled(GROW, image) - 1)
    full[window][letters & limit] = 255
    return full


def _mostly_inside(found: np.ndarray, reach: np.ndarray) -> np.ndarray:
    """Leaves out the letters of a bubble or sound effect next to this one."""
    kept = np.zeros_like(found)
    for shape, area in _shapes(found):
        if (shape & reach).sum() >= 0.5 * area:
            kept |= shape
    return kept


def _completed(found: np.ndarray, by_rules: np.ndarray) -> np.ndarray:
    """The letters the model found, each with the parts of it that it left out."""
    whole, near = found.copy(), _dilate(found, 1)
    for shape, area in _shapes(by_rules):
        if (shape & near).sum() >= HALF_FOUND * area:
            whole |= shape
    return whole


def _marks_on_paper(gray, inside, in_bubble: bool) -> tuple[np.ndarray, np.ndarray]:
    """Marks enclosed by paper of one colour, and that paper.

    Paper is the region's commonest tone. Outside bubbles it has to be bare,
    and cover half the region, since artwork has marks on it too.
    """
    least, tolerance = (0.1, PAPER_TOLERANCE) if in_bubble else (0.5, BARE_TOLERANCE)
    nothing = np.zeros_like(inside)
    counts = np.bincount(gray[inside], minlength=256).astype(np.float32)
    tone = int(np.convolve(counts, np.ones(9), "same").argmax())
    paper = np.abs(gray.astype(np.int16) - tone) <= tolerance
    marks, sheets = nothing.copy(), nothing.copy()
    for sheet, area in _shapes(paper):
        # Specks of screentone or artwork are no sheet of paper.
        if area < 200 or (sheet & inside).sum() < least * inside.sum():
            continue
        # Art of a colour close to the paper's, such as a drawn page.
        if abs(float(np.median(gray[sheet])) - tone) > 12:
            continue
        outline, _ = cv2.findContours(
            sheet.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
        )
        filled = cv2.drawContours(np.zeros(gray.shape, np.uint8), outline, -1, 1, cv2.FILLED) > 0
        holes = filled & ~sheet
        # Screentone is paper too, but riddled with holes.
        if (holes & inside).sum() > 0.6 * (filled & inside).sum():
            continue
        sheets |= sheet
        for shape, size in _shapes(holes):
            if size >= 2 and (shape & inside).sum() >= 0.5 * size:
                marks |= shape
    if _is_screentone(marks):
        return nothing, nothing
    return marks, sheets


def _is_screentone(marks: np.ndarray) -> bool:
    """Whether most of the marks are many small dots of about one size."""
    _, _, stats, _ = cv2.connectedComponentsWithStats(marks.astype(np.uint8))
    sizes = stats[1:, cv2.CC_STAT_AREA]
    small = sizes[sizes < 30]
    return len(small) > 60 and len(small) > 0.7 * len(sizes)


def _split(gray: np.ndarray, inside: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ink and white: the darkest and lightest tones the region holds."""
    low, high = np.percentile(gray[inside], (2, 98))
    span = high - low
    if span < 40:  # nothing stands out
        return np.zeros_like(inside), np.zeros_like(inside)
    return gray < low + 0.4 * span, gray > high - 0.12 * span


def _solid_shapes(gray, ink, inside, reach) -> np.ndarray:
    """Ink shapes as thick as the region's lettering that don't run on past it."""
    nothing = np.zeros_like(ink)
    depth = cv2.distanceTransform(ink.astype(np.uint8), cv2.DIST_L2, 5)
    peak = (depth >= 1.5) & (depth >= cv2.dilate(depth, np.ones((3, 3))))
    # Measured on shapes big enough to be letters, not on dots or on black
    # hair and clothes that only pass through the region.
    ridge = [
        depth[shape & peak]
        for shape, area in _shapes(ink & _dilate(depth >= 1.2, 2))
        if area >= 40 and (shape & reach).sum() >= STROKE_INSIDE * area
    ]
    ridge = np.concatenate(ridge) if ridge else depth[inside & peak]
    if len(ridge) == 0:
        return nothing
    half = float(np.percentile(ridge, 70))  # half a stroke's width
    core = depth >= max(1.2, 0.45 * half)
    # Back out to the stroke's edge, but not along thin lines that touch it.
    grown = core
    for _ in range(int(np.ceil(half)) + 1):
        grown = _dilate(grown, 1) & ink

    found = []
    for shape, area in _shapes(grown):
        if (
            area >= max(6.0, 1.5 * half * half)
            and (shape & reach).sum() >= STROKE_INSIDE * area
            and depth[shape].max() <= 3.5 * half
        ):
            band = _dilate(shape, 3) & ~_dilate(shape, 1) & ~ink
            found.append((shape, area, float((gray[band] > 215).mean()) if band.any() else 0.0))
    if not found:
        return nothing

    # Lettering over art often has a white edge; then art without one is out.
    areas = np.array([area for _, area, _ in found])
    halos = np.array([halo for _, _, halo in found])
    has_halo = areas[halos > 0.7].sum() > 0.6 * areas.sum()
    kept = nothing.copy()
    for shape, _, halo in found:
        if not has_halo or halo > 0.45:
            kept |= shape
    return kept & reach


def _without_frame(strokes: np.ndarray, inside: np.ndarray) -> np.ndarray:
    """Drop the bubble's own outline: a shape that goes round most of the region."""
    kept = strokes.copy()
    for shape, _ in _shapes(strokes):
        ys, xs = np.nonzero(shape)
        hull = cv2.convexHull(np.column_stack([xs, ys]).astype(np.int32))
        around = cv2.fillConvexPoly(np.zeros(shape.shape, np.uint8), hull, 1) > 0
        if (around & inside).sum() > 0.5 * inside.sum():
            kept &= ~shape
    return kept


def _beside(strokes: np.ndarray, paper: np.ndarray) -> np.ndarray:
    kept = np.zeros_like(strokes)
    for shape, _ in _shapes(strokes):
        if paper[_dilate(shape, 3) & ~shape].mean() >= 0.4:
            kept |= shape
    return kept


def _enclosed_light(light, dark, inside, reach) -> np.ndarray:
    """White and hollow letters: light shapes with ink all round, and that ink."""
    kept = np.zeros_like(light)
    dark_depth = cv2.distanceTransform(dark.astype(np.uint8), cv2.DIST_L2, 5)
    near_dark = _dilate(dark, 2)
    for shape, area in _shapes(light):
        if (
            area < 12
            or area > 0.4 * inside.sum()
            or (shape & reach).sum() < MOSTLY_INSIDE * area
        ):
            continue
        edge = _dilate(shape, 1) & ~shape
        if near_dark[edge].mean() < 0.9:
            continue
        width = cv2.distanceTransform(shape.astype(np.uint8), cv2.DIST_L2, 5).max()
        stroke = dark_depth[_dilate(shape, 5) & dark].max(initial=0)
        # The hole in a letter such as ロ is hemmed in by thicker ink.
        if width < 1.5 or 0.8 * width < stroke < 12:
            continue
        kept |= shape | (_dilate(shape, 5) & dark)
    return kept


def _on_white_patch(light, dark, inside, reach) -> np.ndarray:
    """Lettering on white patches cut out of the tone behind it, patch included."""
    kept = np.zeros_like(light)
    from_ink = cv2.distanceTransform((~dark).astype(np.uint8), cv2.DIST_L2, 5)
    for shape, area in _shapes(light):
        if area < 60 or (shape & reach).sum() < MOSTLY_INSIDE * area:
            continue
        edges, _ = cv2.findContours(
            shape.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
        )
        patch = cv2.drawContours(np.zeros(shape.shape, np.uint8), edges, -1, 1, cv2.FILLED) > 0
        # Letters fill their patch; a wide white shape is a collar or a face.
        if np.percentile(from_ink[shape], 90) > PATCH_WIDTH:
            continue
        ink = (patch & dark).sum() / patch.sum()
        if 0.1 <= ink <= 0.7 and patch.sum() < 0.5 * inside.sum():
            kept |= patch
    return kept


def _thin_letters(gray, ink, inside, reach, others: bool) -> np.ndarray:
    """Lettering as thin as line art, set off by a white rim or by the dots around it.

    Over dots any line art looks the same, so there it is only taken for
    lettering if the region holds no `others`.
    """
    nothing = np.zeros_like(ink)
    within = [
        (shape, area)
        for shape, area in _shapes(ink)
        if area < 0.1 * inside.sum() and (shape & reach).sum() >= STROKE_INSIDE * area
    ]
    found = nothing.copy()
    dot = _dot_size(np.array([area for _, area in within]))
    if dot and others:
        return nothing
    if dot:
        for shape, area in within:
            if area >= 3 * dot:
                found |= shape
    else:
        # Letters that touch dark art come apart from it at a darker threshold.
        darker = ink & (gray < np.percentile(gray[inside], 2) + 50)
        for level in (ink, darker):
            for shape, area in _shapes(level):
                if (
                    4 <= area < 0.1 * inside.sum()
                    and (shape & reach).sum() >= STROKE_INSIDE * area
                    and _has_rim(gray, shape, level)
                ):
                    found |= shape
    # Letters stand together; a lone mark is part of the art.
    groups = [(group & found) for group, _ in _shapes(_dilate(found, 5))]
    largest = max((group.sum() for group in groups), default=0)
    if largest < 0.01 * inside.sum():
        return nothing
    kept = nothing.copy()
    for group in groups:
        if group.sum() >= 0.3 * largest:
            kept |= group
    return kept


def _dot_size(areas: np.ndarray) -> float:
    """Size of the screentone dots among some shapes, or 0 without screentone."""
    small = areas[areas < 30]
    if len(small) < 30 or len(small) < 0.8 * len(areas):
        return 0.0
    size = float(np.median(small))
    alike = (np.abs(small - size) <= max(1.0, 0.4 * size)).mean()
    return size if alike >= 0.7 else 0.0


def _has_rim(gray: np.ndarray, shape: np.ndarray, ink: np.ndarray) -> bool:
    """Whether a shape has a white band around it that ends within a few px.

    On plain paper, as in a face, the white goes on instead.
    """
    ys, xs = np.nonzero(shape)
    window = np.s_[
        max(0, ys.min() - 14) : ys.max() + 15, max(0, xs.min() - 14) : xs.max() + 15
    ]
    gray, shape, ink = gray[window], shape[window], ink[window]
    distance = cv2.distanceTransform((~shape).astype(np.uint8), cv2.DIST_L2, 5)
    band = (distance > 1.5) & (distance <= 3) & ~_dilate(ink & ~shape, 1)
    beyond = (distance > 6) & (distance <= 12)
    if not band.any() or not beyond.any():
        return False
    white = gray > RIM_WHITE
    return white[band].mean() >= RIM and white[beyond].mean() <= RIM_ENDS


def _outline(gray: np.ndarray, letters: np.ndarray, dark: np.ndarray) -> np.ndarray:
    """The white band drawn around dark letters so they stand out from the art."""
    distance = cv2.distanceTransform((~letters).astype(np.uint8), cv2.DIST_L2, 5)
    white = []
    for step in range(1, MAX_OUTLINE + 1):
        ring = gray[(distance > step) & (distance <= step + 1)]
        white.append(float((ring > 215).mean()) if len(ring) else 0.0)
    if white[1] < 0.7:
        return np.zeros_like(letters)
    # A spotless band shows even against sparse dots; a rough one needs contrast.
    drop = 0.85 if white[1] > 0.95 else 0.6
    for step in range(2, MAX_OUTLINE):
        if white[step] < drop * white[1]:
            # White that thins out slowly is bare paper with art here and there.
            if step >= NARROW_OUTLINE and white[step - 2] - white[step] < ABRUPT:
                break
            return (distance <= step + 1) & ~dark
    return np.zeros_like(letters)  # plain paper, not an outline


def _shapes(mask: np.ndarray):
    """Each connected shape of a mask, as a mask of its own, with its area."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    for label in range(1, count):
        yield labels == label, int(stats[label, cv2.CC_STAT_AREA])


def _dilate(mask: np.ndarray, by: int) -> np.ndarray:
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * by + 1, 2 * by + 1))
    return cv2.dilate(mask.astype(np.uint8), kernel) > 0


def _scaled(pixels: int, image: np.ndarray) -> int:
    """`pixels` on a page up to 1600 px, more on larger scans."""
    return max(pixels, round(pixels * max(image.shape[:2]) / 1600))

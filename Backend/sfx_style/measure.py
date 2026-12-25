"""Measuring the look and the shape of a drawn sound effect.

Everything is read from the original page: what the letters are filled with,
the edges around them, and the line they are set along. All lengths are in
page pixels. Field names are the editor's, which stores the result as it is.
"""

from dataclasses import asdict, dataclass, field

import cv2
import numpy as np

from inpainting.text_mask import Finder, letter_mask

UP = 4  # letters are measured at this scale, since edges are often 1-2 px wide
INK = 110  # darkest tones, on the 0-255 scale
FAINT_INK = (110, 140, 165)  # tried in turn, as a 1 px outline is grey on a scan
WHITE = 215
SPINE = 5  # points along the line of letters
CONTEXT = 24  # px kept around the letters
CAPTION_LENGTH = 4.6  # times as long as wide: a line of text, not a sound
CAPTION_PIECES = 14  # separate strokes, more than a few letters have
MOST_TILT = 12  # degrees


@dataclass
class SfxStyle:
    kind: str = "sfx"  # or "caption": ordinary text set over the artwork
    fill: str = "solid"  # "solid", "tone" (screentone) or "hollow"
    tone: int = 0  # grey of the fill, 0 black to 255 white
    dotPitch: float = 0.0  # px between screentone dots, 0 for an even grey
    outline: float = 0.0  # px, the dark line around a tone or hollow fill
    edge: float = 2.0  # px, the white band outside it all
    stroke: float = 6.0  # px, how thick the letters' strokes are
    roughness: float = 0.0  # 0 clean to 1 ragged
    tilt: float = 0.0  # degrees the letters lean, clockwise
    vertical: bool = True  # whether the letters run down the page
    spine: list[dict] = field(default_factory=list)  # {x, y, size} along the letters
    confident: bool = True


def measure(image: np.ndarray, region: np.ndarray, find: Finder | None = None) -> dict:
    """Style of the sound effect in `region`, a page-sized mask, on a BGR page.

    `find` is the model that finds the lettering, if there is one.
    """
    mask = letter_mask(image, region, find=find)
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return asdict(_fallback(region))
    window = np.s_[
        max(0, ys.min() - CONTEXT) : ys.max() + CONTEXT + 1,
        max(0, xs.min() - CONTEXT) : xs.max() + CONTEXT + 1,
    ]
    origin = np.array([window[1].start, window[0].start], np.float32)
    gray = cv2.cvtColor(image[window], cv2.COLOR_BGR2GRAY)
    big = cv2.resize(gray, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    near = cv2.resize(mask[window], big.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0

    inside = cv2.resize(region[window], big.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0

    ink = _main_group((big < INK) & near, inside)
    if ink.sum() < 30 * UP * UP:
        return asdict(_fallback(region))
    style = SfxStyle()
    body, holes = _filled(ink)
    for level in FAINT_INK:
        fainter = _main_group((big < level) & near, inside)
        outer, enclosed = _filled(fainter)
        if _is_outlined(fainter, outer, enclosed):
            ink, body, holes = fainter, outer, enclosed
            _read_fill(style, big, body, holes)
            break
    else:
        tone = int(np.percentile(big[ink], 25))
        style.tone = tone if tone >= 70 else 0
    shape = body if style.fill != "solid" else ink
    style.stroke = round(_stroke_width(shape) / UP, 2)
    style.edge = _white_edge(big, body)
    style.roughness = _roughness(shape, style.stroke * UP)
    _read_line(style, body, origin)
    style.tilt = _tilt(shape)
    return asdict(style)


def _fallback(region: np.ndarray) -> SfxStyle:
    """Black with a white edge, along the longer side of the region."""
    style = SfxStyle(confident=False)
    x, y, width, height = cv2.boundingRect(region)
    style.vertical = height >= width
    across = 0.8 * min(width, height)
    for t in np.linspace(0, 1, SPINE):
        along = (x + width / 2, y + t * height) if style.vertical else (x + t * width, y + height / 2)
        style.spine.append({"x": along[0], "y": along[1], "size": across})
    return style


def _main_group(ink: np.ndarray, inside: np.ndarray) -> np.ndarray:
    """The lettering without the bits of art and panel border found along with it."""
    _, pieces = cv2.connectedComponents(ink.astype(np.uint8))
    sizes = np.bincount(pieces.ravel())
    within = np.bincount(pieces[inside], minlength=len(sizes))
    ink = ink & (within >= 0.5 * sizes)[pieces]
    ys, xs = np.nonzero(ink)
    if len(xs) == 0:
        return ink
    reach = max(3, int(0.05 * max(np.ptp(xs), np.ptp(ys))))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * reach + 1, 2 * reach + 1))
    _, groups = cv2.connectedComponents(cv2.dilate(ink.astype(np.uint8), kernel))
    sizes = np.bincount(groups[ink], minlength=groups.max() + 1)
    large = sizes >= 0.2 * sizes.max()
    # A small kana, as in プッ, comes last: a small piece below the others, all in the region.
    bottom = np.nonzero(ink & large[groups])[0].max()
    within = np.bincount(groups[ink & inside], minlength=len(sizes))
    for group in np.flatnonzero(~large & (sizes >= 0.1 * sizes.max()) & (within >= 0.97 * sizes)):
        large[group] = np.nonzero(ink & (groups == group))[0].min() >= bottom
    return ink & large[groups]


def _filled(ink: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The letters with everything they enclose, and just what they enclose."""
    # Closes the gaps of a brushed outline.
    closed = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((UP + 1, UP + 1), np.uint8))
    outline, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    body = cv2.drawContours(np.zeros_like(closed), outline, -1, 1, cv2.FILLED) > 0
    return body, body & ~ink


def _is_outlined(ink, body, holes) -> bool:
    """Whether the ink only goes round the letters, judged by how much it encloses."""
    _, pieces = cv2.connectedComponents(body.astype(np.uint8))
    inked = np.bincount(pieces[ink & body], minlength=pieces.max() + 1)
    hollow = np.bincount(pieces[holes], minlength=pieces.max() + 1)
    enclosing = inked[hollow > 0.45 * inked].sum()
    return holes.sum() >= 0.5 * ink.sum() and enclosing >= 0.6 * ink.sum()


def _read_fill(style: SfxStyle, big, body, holes) -> None:
    """The tone inside outlined letters, and how wide their outline is."""
    depth = cv2.distanceTransform(body.astype(np.uint8), cv2.DIST_L2, 5)
    inside = _erode(holes, UP // 2)
    if inside.sum() < 20 * UP * UP:
        inside = holes
    tone = float(big[inside].mean())
    # The outline ends where the fill's tone takes over.
    width = 1
    limit = int(depth.max())
    halfway = (tone + 40) / 2
    while width < limit:
        ring = big[(depth > width) & (depth <= width + 1)]
        if len(ring) and ring.mean() > halfway:
            break
        width += 1
    style.outline = round(max(1.0, width / UP), 2)
    if tone > 225:
        style.fill, style.tone = "hollow", 255
    else:
        style.fill, style.tone = "tone", int(tone)
        style.dotPitch = _dot_pitch(big, inside, tone)


def _dot_pitch(big: np.ndarray, inside: np.ndarray, tone: float) -> float:
    """Spacing of a screentone's dots from how it repeats, or 0 for an even grey."""
    if big[inside].std() < 8:
        return 0.0
    signal = np.where(inside, big.astype(np.float32) - tone, 0)
    weight = inside.astype(np.float32)

    def repeat(image):
        spectrum = np.fft.rfft2(image)
        return np.fft.irfft2(np.abs(spectrum) ** 2, image.shape)

    overlap = repeat(weight)
    match = repeat(signal) / np.maximum(overlap, 1)
    match /= max(float(match[0, 0]), 1e-6)
    match[overlap < 0.25 * overlap[0, 0]] = 0
    reach = min(14 * UP, min(big.shape) // 2 - 1)
    near = match[:reach, :reach]
    ys, xs = np.nonzero((near >= cv2.dilate(near, np.ones((5, 5)))) & (near > 0.15))
    distances = np.hypot(ys, xs)
    distances = distances[distances >= 2.2 * UP]
    # The nearest repeat, not one of its multiples.
    return round(float(distances.min()) / UP, 2) if len(distances) else 0.0


def _stroke_width(shape: np.ndarray) -> float:
    depth = cv2.distanceTransform(shape.astype(np.uint8), cv2.DIST_L2, 5)
    ridge = depth[(depth >= 1.5) & (depth >= cv2.dilate(depth, np.ones((3, 3))))]
    return 2 * float(np.percentile(ridge, 85)) if len(ridge) else 2.0


def _white_edge(big: np.ndarray, body: np.ndarray) -> float:
    """Width of the white band around the letters.

    On white paper it can't be seen; a thin one is assumed, for where the
    English reaches over the artwork.
    """
    distance = cv2.distanceTransform((~body).astype(np.uint8), cv2.DIST_L2, 5)
    white = []
    for px in range(1, 8):
        ring = big[(distance > px * UP) & (distance <= (px + 1) * UP)]
        white.append(float((ring > WHITE).mean()) if len(ring) else 1.0)
    if white[0] < 0.6:
        return 0.0
    for px in range(1, len(white)):
        if white[px] < 0.75 * white[0]:
            return float(px + 1)
    return 2.0


def _roughness(shape: np.ndarray, stroke: float) -> float:
    """How far the letters' edges wander from a smoothed version of themselves."""
    outline, _ = cv2.findContours(shape.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    strays, weights = [], []
    sigma = max(3.0, 0.35 * stroke)
    pad = int(3 * sigma)
    for contour in outline:
        points = contour[:, 0].astype(np.float32)
        # Specks have no edge to speak of, least of all beside thick letters.
        if len(points) < max(40, pad):
            continue
        ring = np.concatenate([points[-pad:], points, points[:pad]])
        smooth = cv2.GaussianBlur(ring, (1, 2 * pad + 1), sigma, sigmaY=sigma)[pad:-pad]
        strays.append(float(np.hypot(*(points - smooth).T).mean()))
        weights.append(len(points))
    if not strays:
        return 0.0
    stray = float(np.average(strays, weights=weights)) / max(stroke, 1)
    return round(float(np.clip((stray - 0.04) / 0.12, 0, 1)), 2)


def _read_line(style: SfxStyle, body: np.ndarray, origin: np.ndarray) -> None:
    """Fit the line the letters are set along, and how large they are on the way."""
    ys, xs = np.nonzero(body)
    points = np.column_stack([xs, ys]).astype(np.float32)
    centre = points.mean(axis=0)
    values, vectors = np.linalg.eigh(np.cov((points - centre).T))
    axis = vectors[:, 1]
    if values[1] < 1.35 * values[0]:
        axis = np.array([0.0, 1.0])  # no clear direction: Japanese runs downwards
    style.vertical = bool(abs(axis[1]) >= abs(axis[0]))
    if axis[1 if style.vertical else 0] < 0:
        axis = -axis
    across = np.array([-axis[1], axis[0]])
    along_px = (points - centre) @ axis
    across_px = (points - centre) @ across

    low, high = np.percentile(along_px, (0.2, 99.8))
    length = float(high - low)
    width = float(np.subtract(*np.percentile(across_px, (99.5, 0.5))))
    _, _, stats, _ = cv2.connectedComponentsWithStats(body.astype(np.uint8))
    pieces = (stats[1:, cv2.CC_STAT_AREA] >= 6 * UP * UP).sum()
    # Nobody outlines a spoken line, so outlined letters are always a sound.
    if not style.outline and (
        length / max(width, 1) > CAPTION_LENGTH
        or pieces >= CAPTION_PIECES
        or _columns(across_px, along_px) > 1
    ):
        style.kind = "caption"

    # Middle and width of the letters in overlapping stretches of the line.
    middles, widths, places = [], [], []
    for t in np.linspace(0.12, 0.88, 7):
        here = across_px[np.abs((along_px - low) / length - t) < 0.17]
        if len(here) < 50:
            continue
        first, last = np.percentile(here, (1, 99))
        places.append(t)
        middles.append((first + last) / 2)
        widths.append(last - first)
    bend = np.polyfit(places, middles, 2 if len(places) >= 5 else 0)
    taper = np.polyfit(places, widths, 1 if len(places) >= 3 else 0)
    largest, smallest = max(widths), 0.45 * max(widths)
    for t in np.linspace(0, 1, SPINE):
        place = centre + axis * (low + t * length) + across * np.polyval(bend, t)
        size = float(np.clip(np.polyval(taper, t), smallest, largest))
        x, y = place / UP + origin
        style.spine.append(
            {"x": round(float(x), 1), "y": round(float(y), 1), "size": round(size / UP, 1)}
        )


def _columns(across: np.ndarray, along: np.ndarray) -> int:
    """Lines of text side by side, each several letters long."""
    low, high = across.min(), across.max()
    counts, edges = np.histogram(across, bins=max(8, int((high - low) / UP)))
    filled = counts > 0.03 * counts.max()
    columns, start = 0, None
    for index, there in enumerate([*filled, False]):
        if there and start is None:
            start = index
        elif not there and start is not None:
            here = along[(across >= edges[start]) & (across <= edges[index])]
            if np.ptp(here) > 3 * (edges[index] - edges[start]):
                columns += 1
            start = None
    return columns


def _tilt(shape: np.ndarray) -> float:
    """Lean of the letters, from the edges of their level strokes."""
    soft = cv2.GaussianBlur(shape.astype(np.float32), (0, 0), 1.2 * UP)
    dx = cv2.Sobel(soft, cv2.CV_32F, 1, 0)
    dy = cv2.Sobel(soft, cv2.CV_32F, 0, 1)
    strength = np.hypot(dx, dy)
    # Direction of the edge itself, from -90 to 90 with 0 level.
    angle = (np.degrees(np.arctan2(dy, dx)) + 90 + 90) % 180 - 90
    level = (np.abs(angle) <= 35) & (strength > 0.25 * strength.max())
    if strength[level].sum() < 0.15 * strength.sum():
        return 0.0
    counts, edges = np.histogram(angle[level], bins=70, range=(-35, 35), weights=strength[level])
    counts = np.convolve(counts, np.ones(9) / 9, "same")
    peak = int(counts.argmax())
    if counts[peak] < 1.6 * counts.mean():
        return 0.0
    # Slanted strokes belong to some letters, so only part of it is lean.
    lean = 0.6 * float((edges[peak] + edges[peak + 1]) / 2)
    return round(float(np.clip(lean, -MOST_TILT, MOST_TILT)), 1) if abs(lean) >= 3 else 0.0


def _erode(mask: np.ndarray, by: int) -> np.ndarray:
    return cv2.erode(mask.astype(np.uint8), np.ones((2 * by + 1, 2 * by + 1), np.uint8)) > 0

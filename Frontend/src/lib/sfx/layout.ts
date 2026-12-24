/** Places the letters of an English sound effect where the Japanese ones stood. */
import type { SfxSpinePoint, SfxStyle } from '$lib/stores/EditorTypes';

/** A letter's advance width, as a share of the font's capital height. */
export interface Letter {
	char: string;
	ratio: number;
}

export interface PlacedLetter {
	char: string;
	/** Centre, in page pixels. */
	x: number;
	y: number;
	width: number;
	/** Height of a capital. */
	height: number;
	/** Radians, clockwise. */
	angle: number;
}

const MOST_STRETCH = 1.6; // lettering is often drawn taller or wider, up to a point
const ACROSS = 1.45; // a level word may reach past the column the original stood in
const GAP = 0.94; // share of its cell a letter fills
const SMALL = /[.,'’\-–~…]/;

/** Repeatable random numbers from 0 to 1. */
export function seeded(seed: number): () => number {
	let state = seed >>> 0 || 1;
	return () => {
		state = (state + 0x6d2b79f5) >>> 0;
		let t = Math.imul(state ^ (state >>> 15), state | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

interface SpineSpot {
	x: number;
	y: number;
	size: number;
	angle: number;
}

/** The point a share `t` of the way along the line, and which way the line runs there. */
function along(spine: SfxSpinePoint[], t: number): SpineSpot {
	const lengths = spine.slice(1).map((p, i) => Math.hypot(p.x - spine[i].x, p.y - spine[i].y));
	const total = lengths.reduce((sum, l) => sum + l, 0);
	let left = Math.min(Math.max(t, 0), 1) * total;
	let i = 0;
	while (i < lengths.length - 1 && left > lengths[i]) left -= lengths[i++];
	const [a, b] = [spine[i], spine[i + 1]];
	const f = lengths[i] ? left / lengths[i] : 0;
	return {
		x: a.x + (b.x - a.x) * f,
		y: a.y + (b.y - a.y) * f,
		size: a.size + (b.size - a.size) * f,
		angle: Math.atan2(b.y - a.y, b.x - a.x)
	};
}

function spineLength(spine: SfxSpinePoint[]): number {
	return spine
		.slice(1)
		.reduce((sum, p, i) => sum + Math.hypot(p.x - spine[i].x, p.y - spine[i].y), 0);
}

/** Splits the line into one cell per letter, larger where the original was larger. */
function cells(spine: SfxSpinePoint[], shares: number[]) {
	let middles = shares.map((_, i) => (i + 0.5) / shares.length);
	let result: { spot: SpineSpot; length: number }[] = [];
	for (let pass = 0; pass < 3; pass++) {
		const spots = middles.map((t) => along(spine, t));
		const weights = shares.map((share, i) => share * spots[i].size);
		const total = weights.reduce((sum, w) => sum + w, 0);
		let start = 0;
		middles = weights.map((w) => {
			const middle = (start + w / 2) / total;
			start += w;
			return middle;
		});
		const length = spineLength(spine);
		result = weights.map((w, i) => ({
			spot: along(spine, middles[i]),
			length: (w / total) * length
		}));
	}
	return result;
}

/** One letter below the other, each upright apart from the original's lean. */
function stacked(letters: Letter[], spine: SfxSpinePoint[], tilt: number): PlacedLetter[] {
	const shares = letters.map((l) => (l.char === ' ' ? 0.4 : SMALL.test(l.char) ? 0.5 : 1));
	return cells(spine, shares).map(({ spot, length }, i) => {
		const { char, ratio } = letters[i];
		let height = (length / shares[i]) * GAP;
		let width = Math.min(spot.size, ratio * height * MOST_STRETCH);
		if (width < 0.75 * ratio * height) height = width / (0.75 * ratio);
		return { char, x: spot.x, y: spot.y, width, height, angle: tilt };
	});
}

/** The word running along the line, turned with it. */
function running(letters: Letter[], spine: SfxSpinePoint[]): PlacedLetter[] {
	return cells(
		spine,
		letters.map((l) => l.ratio)
	).map(({ spot, length }, i) => {
		const { char, ratio } = letters[i];
		const height = Math.min(spot.size, (length / ratio) * MOST_STRETCH);
		const width = Math.min(length * GAP, ratio * height * MOST_STRETCH);
		return { char, x: spot.x, y: spot.y, width, height, angle: spot.angle };
	});
}

/** The word level across the middle of a line that runs down. */
function across(letters: Letter[], spine: SfxSpinePoint[], tilt: number): PlacedLetter[] {
	const middle = along(spine, 0.5);
	const half = (Math.max(...spine.map((p) => p.size)) * ACROSS) / 2;
	const height = spineLength(spine);
	const ends = [-1, 1].map((side) => ({
		x: middle.x + side * half * Math.cos(tilt),
		y: middle.y + side * half * Math.sin(tilt),
		size: height
	}));
	return running(letters, ends);
}

/** How large the letters read: the size of an unstretched letter in the same place. */
function legibleSize(placed: PlacedLetter[], letters: Letter[]): number {
	const sizes = placed
		.map((p, i) => Math.min(p.height, p.width / letters[i].ratio))
		.filter((_, i) => letters[i].char !== ' ')
		.sort((a, b) => a - b);
	return sizes[Math.floor(sizes.length / 2)] ?? 0;
}

export function layoutSfx(letters: Letter[], style: SfxStyle, seed: number): PlacedLetter[] {
	if (letters.length === 0 || style.spine.length < 2) return [];
	const spine = scaledSpine(style.spine, style.scale ?? 1);
	const tilt = (style.tilt * Math.PI) / 180;

	let placed: PlacedLetter[];
	let upright = false; // stacked letters stay upright when the word is bent
	if (!style.vertical) {
		placed = running(letters, spine);
	} else if (style.arrange && style.arrange !== 'auto') {
		if (style.arrange === 'rotated') placed = running(letters, spine);
		else placed = (style.arrange === 'across' ? across : stacked)(letters, spine, tilt);
		upright = style.arrange === 'stacked';
	} else {
		// Level words read best, turned ones and tall stacks worst, so size alone
		// doesn't decide.
		const options = [
			{ placed: stacked(letters, spine, tilt), ease: Math.min(1, 5 / letters.length) },
			{ placed: across(letters, spine, tilt), ease: 1.2 },
			{ placed: running(letters, spine), ease: 0.7 }
		];
		const worth = (o: (typeof options)[number]) => legibleSize(o.placed, letters) * o.ease;
		const best = options.reduce((best, o) => (worth(o) > worth(best) ? o : best));
		placed = best.placed;
		upright = best === options[0];
	}

	placed = bent(placed, style.curve ?? 0, upright);
	placed = turned(placed, ((style.turn ?? 0) * Math.PI) / 180);

	// A little unevenness, as in anything lettered by hand.
	const random = seeded(seed);
	const loose = 0.35 + 0.65 * style.roughness;
	return placed.map((p) => ({
		...p,
		angle: p.angle + (random() - 0.5) * 0.14 * loose,
		height: p.height * (1 - random() * 0.1 * loose)
	}));
}

function middleOf(points: { x: number; y: number }[]) {
	return {
		x: points.reduce((sum, p) => sum + p.x, 0) / points.length,
		y: points.reduce((sum, p) => sum + p.y, 0) / points.length
	};
}

/** Bows the word into an arc around its middle. */
function bent(placed: PlacedLetter[], curve: number, upright: boolean): PlacedLetter[] {
	const [first, last] = [placed[0], placed[placed.length - 1]];
	const length = Math.hypot(last.x - first.x, last.y - first.y);
	if (!curve || length === 0) return placed;
	const [ux, uy] = [(last.x - first.x) / length, (last.y - first.y) / length];
	const middle = middleOf(placed);
	return placed.map((p) => {
		const t = (2 * ((p.x - middle.x) * ux + (p.y - middle.y) * uy)) / length;
		const shift = curve * 0.25 * length * (t * t - 1 / 3);
		return {
			...p,
			x: p.x - shift * uy,
			y: p.y + shift * ux,
			angle: p.angle + (upright ? 0 : Math.atan(curve * t))
		};
	});
}

/** Turns the whole word around its middle. */
function turned(placed: PlacedLetter[], angle: number): PlacedLetter[] {
	if (!angle) return placed;
	const middle = middleOf(placed);
	const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
	return placed.map((p) => ({
		...p,
		x: middle.x + (p.x - middle.x) * cos - (p.y - middle.y) * sin,
		y: middle.y + (p.x - middle.x) * sin + (p.y - middle.y) * cos,
		angle: p.angle + angle
	}));
}

function scaledSpine(spine: SfxSpinePoint[], scale: number): SfxSpinePoint[] {
	const { x, y } = middleOf(spine);
	return spine.map((p) => ({
		x: x + (p.x - x) * scale,
		y: y + (p.y - y) * scale,
		size: p.size * scale
	}));
}

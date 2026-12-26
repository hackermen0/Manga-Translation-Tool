/**
 * Lays out dialogue inside a bubble's real shape. The editor and the export both
 * draw what `layoutLettering` returns, so they always match.
 */
import english from 'hyphen/en-us';
import type { Point, TypesetStyle } from '$lib/stores/EditorTypes';

/** A run of text and where it starts: left edge and baseline, in page pixels. */
export interface LetteringPiece {
	text: string;
	x: number;
	y: number;
}

export interface Lettering {
	fontSize: number;
	pieces: LetteringPiece[];
	box: { x: number; y: number; width: number; height: number };
}

/** What may follow a part of the text when a line ends there. */
type Break = 'space' | 'hyphen' | 'syllable' | 'newline';
interface Part {
	text: string;
	then: Break;
}
interface Line {
	text: string;
	length: number;
}

/** Dialogue size on a page 1000 px high, before shrinking to fit. */
const NORMAL_SIZE = 20;
/** Automatic lettering never gets smaller than this share of it, which is hard to read. */
const SMALLEST = 0.45;
/** Width to height that blocks of English look best at, where the shape leaves a choice. */
const GOOD_ASPECT = 1.4;
/**
 * In a shape at least this many times as wide as it is tall, text stays on one line if that
 * takes no more than this share of the width.
 */
const FLAT = { shape: 1.8, line: 0.92 };
/** Shortest word that may be split between syllables. */
const SPLIT_LETTERS = 7;
/**
 * Breaking after a hyphen, as in a name, and then between syllables is tried only when
 * the text is below a share of the normal size, and must make it so much larger.
 */
const HYPHEN_BREAK = { below: 0.9, gain: 1.25 };
const SYLLABLE_BREAK = { below: 0.55, gain: 1.5 };
/** For finding out how large text could be in a shape if no word stood in the way. */
const EASY_BREAK = { below: 0.75, gain: 1.2 };
const SOFT_HYPHEN = '\u00AD';

export function getBBox(points: Point[]) {
	if (!points || points.length === 0) return { x: 0, y: 0, width: 0, height: 0 };
	const xs = points.map((p) => p.x);
	const ys = points.map((p) => p.y);
	const minX = Math.min(...xs);
	const minY = Math.min(...ys);
	const maxX = Math.max(...xs);
	const maxY = Math.max(...ys);
	return {
		x: minX,
		y: minY,
		width: maxX - minX,
		height: maxY - minY
	};
}

/**
 * The characters to draw so that `text` looks right in the given font.
 *
 * Komika Hands draws a double quote for the straight apostrophe, but has a proper
 * curly one. Everything that measures or draws lettering must go through this.
 */
export function toFontText(text: string, fontFamily: string): string {
	return fontFamily === 'Komika Hands' ? text.replaceAll("'", '\u2019') : text;
}

export function fontOf(style: TypesetStyle, size: number): string {
	const italic = style.fontStyle === 'italic' ? 'italic ' : '';
	return `${italic}${style.fontWeight} ${size}px "${style.fontFamily}", "Comic Neue", "Comic Sans MS", sans-serif`;
}

/** Without its own font, a sound effect gets one that also suits it. */
export function sfxFontOf(fontFamily: string, size: number): string {
	return `${size}px "${fontFamily}", "Bangers", sans-serif`;
}

/**
 * Kerning is off wherever lettering is measured or drawn: some comic fonts pull commas and full
 * stops so far under the letter before them that they can't be told apart.
 */
export const KERNING = 'none';

/** Usual dialogue size for a page. A spread or a long strip counts as pages of normal shape. */
export function normalFontSize(page: { width: number; height: number }): number {
	const height = Math.min(page.height, page.width * 1.45);
	return Math.max(8, Math.round((height * NORMAL_SIZE) / 1000));
}

/** The pieces text may be broken into: whole words, or also after hyphens, or between syllables too. */
export function splitText(text: string, at: 'words' | 'hyphens' | 'syllables'): Part[] {
	const parts: Part[] = [];
	for (const paragraph of text.split('\n')) {
		for (const word of paragraph.split(/\s+/).filter(Boolean)) {
			// After the last of a row of hyphens, but not before any closing punctuation.
			const pieces = at === 'words' ? [word] : splitAtHyphens(word);
			pieces.forEach((piece, i) => {
				const last = i === pieces.length - 1 ? 'space' : 'hyphen';
				if (at !== 'syllables') return parts.push({ text: piece, then: last });
				// Long rows of marks, like "~~~...!!", may be cut after three of a kind.
				piece.split(/(?<=(?:~~~|\.\.\.|!!!|\?\?\?))(?=[~.!?]{3})/).forEach((run, r, runs) => {
					hyphenate(run).forEach((text, j, cuts) =>
						parts.push({
							text,
							then: j < cuts.length - 1 ? 'syllable' : r < runs.length - 1 ? 'hyphen' : last
						})
					);
				});
			});
		}
		if (parts.length) parts[parts.length - 1].then = 'newline';
	}
	return parts;
}

/** Cuts a word after its hyphens, except those of a stutter, as in "W-why" or "th-that". */
function splitAtHyphens(word: string): string[] {
	const pieces: string[] = [];
	for (const piece of word.split(/(?<=[^-]-+)(?=[\p{L}\d])/u)) {
		const start = pieces
			.at(-1)
			?.match(/(?:^|[^\p{L}\d])(\p{L}{1,2})-+$/u)?.[1]
			.toLowerCase();
		const stutter =
			start?.length === 1 ||
			(start && piece.toLowerCase().startsWith(start) && /^\p{L}{3}/u.test(piece));
		if (stutter) pieces.push(pieces.pop() + piece);
		else pieces.push(piece);
	}
	return pieces;
}

function hyphenate(word: string): string[] {
	if ((word.match(/\p{L}/gu)?.length ?? 0) < SPLIT_LETTERS) return [word];
	// The patterns are for lower case; the cuts are then made in the text as typed.
	const marked = english
		.hyphenateSync(word.toLowerCase(), { hyphenChar: SOFT_HYPHEN })
		.split(SOFT_HYPHEN);
	if (marked.join('').length !== word.length) return [word];
	const pieces: string[] = [];
	let at = 0;
	for (const piece of marked) {
		pieces.push(word.slice(at, (at += piece.length)));
	}
	// At least two letters before a cut and three after it.
	const letters = (text: string) => text.match(/\p{L}/gu)?.length ?? 0;
	while (pieces.length > 1 && letters(pieces[0]) < 2) pieces.splice(0, 2, pieces[0] + pieces[1]);
	while (pieces.length > 1 && letters(pieces.at(-1)!) < 3) {
		pieces.splice(-2, 2, pieces.at(-2)! + pieces.at(-1)!);
	}
	return pieces;
}

/** How far the shape reaches left and right of `x` between two heights. */
function roomAround(points: Point[], x: number, top: number, bottom: number): number {
	let room = Infinity;
	for (const y of [top, (top + bottom) / 2, bottom]) {
		const crossings: number[] = [];
		points.forEach((a, i) => {
			const b = points[(i + 1) % points.length];
			if (a.y <= y !== b.y <= y) crossings.push(a.x + ((y - a.y) / (b.y - a.y)) * (b.x - a.x));
		});
		const left = Math.max(...crossings.filter((c) => c <= x), -Infinity);
		const right = Math.min(...crossings.filter((c) => c > x), Infinity);
		const inside = crossings.filter((c) => c > x).length % 2 === 1;
		room = Math.min(room, inside ? Math.min(x - left, right - x) : 0);
	}
	return room;
}

/** Centre of the shape's area, which a bubble's thin tail hardly moves. */
export function centreOf(points: Point[]): Point {
	let area = 0;
	let x = 0;
	let y = 0;
	points.forEach((a, i) => {
		const b = points[(i + 1) % points.length];
		const cross = a.x * b.y - b.x * a.y;
		area += cross;
		x += (a.x + b.x) * cross;
		y += (a.y + b.y) * cross;
	});
	const box = getBBox(points);
	if (Math.abs(area) < 1) return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
	return { x: x / (3 * area), y: y / (3 * area) };
}

/** Length of the line made of parts `from` to `to`. */
type Measure = (from: number, to: number) => number;

/** The line made of parts `from` to `to`, with a hyphen if it ends inside a word. */
function lineOf(parts: Part[], from: number, to: number): string {
	let text = '';
	for (let i = from; i <= to; i++) {
		text += parts[i].text;
		if (i < to && parts[i].then === 'space') text += ' ';
	}
	return parts[to].then === 'syllable' ? `${text}-` : text;
}

/**
 * The best way to break the text into exactly as many lines as there are `rooms`,
 * or null if it doesn't fit. Lines come out in proportion to their room, so the
 * text takes the shape of the bubble.
 */
function breakLines(
	parts: Part[],
	rooms: number[],
	measure: Measure,
	force: boolean
): { ends: number[]; cost: number } | null {
	const count = parts.length;
	let total = 0;
	for (let i = 0; i < count; i++) total += measure(i, i);
	const scale = rooms.reduce((a, b) => a + b, 0) / Math.max(total, 1) ** 2;
	// costs[j]: cheapest way to set the first j parts in the lines so far.
	let costs = new Array<number>(count + 1).fill(Infinity);
	costs[0] = 0;
	const starts: number[][] = [];
	for (const room of rooms) {
		const next = new Array<number>(count + 1).fill(Infinity);
		const start = new Array<number>(count + 1).fill(0);
		for (let from = 0; from < count; from++) {
			if (costs[from] === Infinity) continue;
			// A word is cut once at most, so a line may not start and end inside the same one.
			let cutBefore = from > 0 && parts[from - 1].then === 'syllable';
			for (let to = from; to < count; to++) {
				const { then } = parts[to];
				const length = measure(from, to);
				const over = Math.max(0, length - room);
				if (then !== 'syllable') cutBefore = false;
				if ((!over || force) && !cutBefore) {
					const cut = then === 'syllable' ? 1.5 : then === 'hyphen' ? 0.15 : 0;
					const spill = over ? 20 + (20 * over) / Math.max(room, 1) : 0;
					const cost = costs[from] + (length ** 2 / Math.max(room, 1)) * scale + cut + spill;
					if (cost < next[to + 1]) {
						next[to + 1] = cost;
						start[to + 1] = from;
					}
				}
				// The hyphen of a split word may be all that doesn't fit.
				if (then === 'newline' || (over && then !== 'syllable')) break;
			}
		}
		starts.push(start);
		costs = next;
	}
	if (costs[count] === Infinity) return null;
	const ends: number[] = [];
	for (let line = rooms.length - 1, end = count; line >= 0; end = starts[line--][end]) {
		ends.unshift(end);
	}
	return { ends, cost: costs[count] };
}

/** Inside the shape with a margin, right up to its edge, or in its bounding box at any cost. */
type Fit = 'margin' | 'edge' | 'box';

interface Block {
	lines: Line[];
	centre: Point;
	cost: number;
}

/** Sets the text at one size, or returns null if it doesn't fit the shape. */
function setAt(
	parts: Part[],
	points: Point[],
	centres: Point[],
	size: number,
	style: TypesetStyle,
	measure: Measure,
	fit: Fit
): Block | null {
	const pitch = size * style.lineHeight;
	const box = getBBox(points);
	const shape = box.width / Math.max(box.height, 1);
	const margin = fit === 'margin' ? size * 0.25 : 0;
	const least = 1 + parts.slice(0, -1).filter((p) => p.then === 'newline').length;
	const most = fit === 'box' ? Infinity : Math.floor(box.height / pitch) + 1;
	let found: Block | null = null;
	for (const centre of centres) {
		for (let count = least; count <= Math.min(parts.length, most); count++) {
			const rooms = Array.from({ length: count }, (_, i) => {
				if (fit === 'box') return box.width;
				const middle = centre.y + (i - (count - 1) / 2) * pitch;
				// Capitals reach about this far above and below the middle of the line.
				const half = size * 0.4 + margin;
				return Math.max(
					0,
					2 * (roomAround(points, centre.x, middle - half, middle + half) - margin)
				);
			});
			if (fit !== 'box' && Math.min(...rooms) <= 0) break;
			// Aligned text starts at one edge, so every line gets the same room.
			const even = style.textAlign === 'center' ? rooms : rooms.map(() => Math.min(...rooms));
			const set = breakLines(parts, even, measure, fit === 'box');
			if (!set) continue;
			const lines = set.ends.map((end, i) => {
				const from = i ? set.ends[i - 1] : 0;
				return { text: lineOf(parts, from, end - 1), length: measure(from, end - 1) };
			});
			const width = Math.max(...lines.map((line) => line.length), 1);
			if (count === 1 && shape >= FLAT.shape && width <= rooms[0] * FLAT.line) {
				return { lines, centre, cost: set.cost };
			}
			const aspect = width / (count * pitch);
			const wanted = Math.max(shape, Math.sqrt(GOOD_ASPECT * shape));
			const tall = fit === 'box' ? Math.max(0, (count * pitch) / box.height - 1) * 20 : 0;
			// Someone who breaks lines by hand wants no more breaks than needed.
			const extra = least > 1 ? count - least : 0;
			const cost = set.cost + 0.4 * Math.abs(Math.log(aspect / wanted)) + tall + extra;
			if (!found || cost < found.cost) found = { lines, centre, cost };
		}
	}
	return found;
}

/**
 * Places the text in the shape at the style's size, or the best automatic one up to `normal`.
 * `scale` then makes automatic text smaller, to leave more space around it. The line breaks stay,
 * unless it now fits on one line of a flat shape. `cutEasily` splits words sooner than looks good.
 */
export function layoutLettering(
	typed: string,
	shape: Point[],
	style: TypesetStyle,
	page: { width: number; height: number },
	normal = normalFontSize(page),
	scale = 1,
	cutEasily = false
): Lettering {
	const vertical = style.writingMode === 'vertical';
	// Lettering is always drawn in capitals, which are wider than the typed text.
	const text = toFontText(typed, style.fontFamily).toUpperCase().trim();
	// Vertical text is laid out on its side: its lines are columns, from right to left.
	const points = vertical ? shape.map(({ x, y }) => ({ x: y, y: -x })) : shape;
	const box = getBBox(points);
	const centres = [centreOf(points), { x: box.x + box.width / 2, y: box.y + box.height / 2 }];

	const ctx = document.createElement('canvas').getContext('2d')!;
	ctx.font = fontOf(style, 100);
	ctx.fontKerning = KERNING;
	const spacing = style.letterSpacing ?? 0;
	/** Measures each possible line once, for every size. */
	const measured = (parts: Part[]) => {
		const known: { width: number; count: number }[][] = parts.map(() => []);
		return (size: number): Measure =>
			(from, to) => {
				const { width, count } = (known[from][to] ??= measureLine(lineOf(parts, from, to)));
				return (width * size) / 100 + count * spacing;
			};
	};
	const measureLine = (line: string) => {
		const count = [...line].length;
		return { width: vertical ? count * 100 : ctx.measureText(line).width, count };
	};

	const whole = splitText(text, 'words');
	const hyphens = splitText(text, 'hyphens');
	const split = splitText(text, 'syllables');
	const measures = new Map([whole, hyphens, split].map((parts) => [parts, measured(parts)]));
	const at = (size: number, parts: Part[], fit: Fit = 'margin') =>
		setAt(parts, points, centres, size, style, measures.get(parts)!(size), fit);
	/** Largest size, down from `from`, at which the parts fit. */
	const largest = (parts: Part[], from: number, to: number) => {
		for (let size = from; size >= to; size -= 0.5) {
			const block = at(size, parts);
			if (block) return { size, block };
		}
		return null;
	};

	/** For a size set by hand, where touching the edge is better than a split word. */
	const fitAnyhow = (size: number) =>
		[whole, hyphens, split].reduce<Block | null>(
			(found, parts) => found ?? at(size, parts) ?? at(size, parts, 'edge'),
			null
		) ?? at(size, whole, 'box')!;

	let size = style.fontSize;
	let block: Block | null = null;
	if (!text) return { fontSize: size, pieces: [], box: getBBox(shape) };
	if (style.autoFit) {
		const smallest = normal * SMALLEST;
		let chosen = largest(whole, normal, smallest);
		for (const [parts, { below, gain }] of [
			[hyphens, HYPHEN_BREAK],
			[split, cutEasily ? EASY_BREAK : SYLLABLE_BREAK]
		] as const) {
			if (chosen && chosen.size >= normal * below) break;
			const enough = (chosen?.size ?? 0) * gain;
			chosen = largest(parts, normal, Math.max(enough, smallest)) ?? chosen;
		}
		size = chosen?.size ?? smallest;
		block = chosen?.block ?? null;
		if (scale !== 1) {
			block ??= fitAnyhow(size);
			const smaller = Math.min(size, Math.max(smallest, Math.round(2 * size * scale) / 2));
			const again = box.width >= FLAT.shape * box.height ? at(smaller, whole) : null;
			if (again?.lines.length === 1) {
				block = again;
			} else {
				block.lines = block.lines.map(({ text, length }) => {
					const spaces = [...text].length * spacing;
					return { text, length: ((length - spaces) * smaller) / size + spaces };
				});
			}
			size = smaller;
		}
	}
	block ??= fitAnyhow(size);

	const { lines, centre } = block;
	const pitch = size * style.lineHeight;
	const width = Math.max(...lines.map((line) => line.length));
	const capital = (ctx.measureText('H').actualBoundingBoxAscent * size) / 100;
	const pieces: LetteringPiece[] = [];
	lines.forEach((line, i) => {
		const middle = centre.y + (i - (lines.length - 1) / 2) * pitch;
		const slack = width - line.length;
		const indent = style.textAlign === 'left' ? 0 : style.textAlign === 'right' ? slack : slack / 2;
		// The space after the last letter is not part of the line's look.
		const start = centre.x - (width - spacing) / 2 + indent;
		if (!vertical) {
			pieces.push({ text: line.text, x: start, y: middle + capital / 2 });
			return;
		}
		[...line.text].forEach((char, j) => {
			const wide = (ctx.measureText(char).width * size) / 100;
			const along = start + j * (size + spacing) + size / 2;
			if (char !== ' ') pieces.push({ text: char, x: -middle - wide / 2, y: along + capital / 2 });
		});
	});

	const dx = style.offsetX ?? 0;
	const dy = style.offsetY ?? 0;
	const tall = lines.length * pitch;
	return {
		fontSize: size,
		pieces: pieces.map(({ text, x, y }) => ({ text, x: x + dx, y: y + dy })),
		box: vertical
			? { x: -centre.y - tall / 2 + dx, y: centre.x - width / 2 + dy, width: tall, height: width }
			: { x: centre.x - width / 2 + dx, y: centre.y - tall / 2 + dy, width, height: tall }
	};
}

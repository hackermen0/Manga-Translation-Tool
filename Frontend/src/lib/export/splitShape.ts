/** Cuts a bubble in two: its outline, so text in each half keeps to the real shape, and its text. */
import type { Point } from '$lib/stores/EditorTypes';
import { getBBox } from './textLayout';

/**
 * The halves in the order manga is read: top and bottom for `vertical`, right and left for
 * `horizontal`.
 */
export function splitShape(
	points: Point[],
	direction: 'vertical' | 'horizontal'
): [Point[], Point[]] {
	if (direction === 'horizontal') {
		const flip = ({ x, y }: Point) => ({ x: y, y: x });
		const [left, right] = splitShape(points.map(flip), 'vertical');
		return [right.map(flip), left.map(flip)];
	}
	const box = getBBox(points);
	// Joined bubbles meet where the outline is narrowest, which is seldom the exact middle.
	let cut = box.y + box.height / 2;
	let least = widthAt(points, cut);
	for (let share = 0.3; share <= 0.7; share += 0.02) {
		const y = box.y + box.height * share;
		const width = widthAt(points, y);
		if (width < least * 0.95) [cut, least] = [y, width];
	}
	return [clip(points, cut, -1), clip(points, cut, 1)];
}

/**
 * The text for each half: cut where a line was broken by hand, else between the two sentences
 * nearest the middle, else in the middle.
 */
export function splitInTwo(text: string): [string, string] {
	const lines = text.trim().split('\n');
	if (lines.length > 1) {
		const middle = Math.ceil(lines.length / 2);
		return [lines.slice(0, middle).join('\n'), lines.slice(middle).join('\n')];
	}
	const words = text.trim().split(/\s+/);
	const middle = words.length / 2;
	let cut = Math.ceil(middle);
	let nearest = Infinity;
	words.slice(0, -1).forEach((word, i) => {
		const distance = Math.abs(i + 1 - middle);
		// Not after "...", which is often a pause inside a sentence.
		if (/(?<!\.\.)[.!?~\u2026]["'\u201D\u2019)]*$/.test(word) && distance < nearest) {
			[cut, nearest] = [i + 1, distance];
		}
	});
	return [words.slice(0, cut).join(' '), words.slice(cut).join(' ')];
}

/** How much of the line at `y` is inside the outline. */
function widthAt(points: Point[], y: number): number {
	const xs: number[] = [];
	points.forEach((a, i) => {
		const b = points[(i + 1) % points.length];
		if (a.y <= y !== b.y <= y) xs.push(crossing(a, b, y).x);
	});
	xs.sort((a, b) => a - b);
	return xs.reduce((sum, x, i) => (i % 2 ? sum + x - xs[i - 1] : sum), 0);
}

function crossing(a: Point, b: Point, y: number): Point {
	return { x: a.x + ((y - a.y) / (b.y - a.y)) * (b.x - a.x), y };
}

/** The part of the outline above (side -1) or below (side 1) the line at `y`. */
function clip(points: Point[], y: number, side: -1 | 1): Point[] {
	const inside = (p: Point) => (p.y - y) * side >= 0;
	return points.flatMap((a, i) => {
		const b = points[(i + 1) % points.length];
		const kept = inside(a) ? [{ x: a.x, y: a.y }] : [];
		if (inside(a) !== inside(b) && a.y !== y && b.y !== y) kept.push(crossing(a, b, y));
		return kept;
	});
}

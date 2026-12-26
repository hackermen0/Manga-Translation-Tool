/** Cuts a bubble in two: its outline, so text in each half keeps to the real shape, and its text. */
import type { Point } from '$lib/stores/EditorTypes';
import { centreOf, getBBox } from './textLayout';

export type Direction = 'vertical' | 'horizontal';

/** Outlines are followed in about this many steps when looking for the best cut. */
const STEPS = 160;
/** Either half has at least this share of the area, so that a tail is not taken for a bubble. */
const LEAST_SHARE = 0.12;
/** What a cut counts for at each end that is an inward corner, where two bubbles meet. */
const INWARD = 0.85;
/** How far the halves may lie off the chosen direction: joined bubbles often stand diagonally. */
const MOST_SLANT = Math.tan(Math.PI / 3);

/**
 * The halves in the order manga is read: top and bottom for `vertical`, right and left for
 * `horizontal`. Joined bubbles are cut straight from one side of their neck to the other, at
 * whatever angle that is, so that each keeps all of its own shape.
 */
export function splitShape(points: Point[], direction: Direction): [Point[], Point[]] {
	const halves = bestCut(points, direction) ?? cutInTheMiddle(points, direction);
	const [a, b] = halves.map(centreOf);
	const isInOrder = direction === 'vertical' ? a.y <= b.y : a.x >= b.x;
	return isInOrder ? halves : [halves[1], halves[0]];
}

/** The outline from before a cut, if these two were cut from each other and still touch there. */
export function rejoin(a: Point[], b: Point[]): Point[] | null {
	const same = (p: Point, q: Point) => distance(p, q) < 0.01;
	const from = (points: Point[], start: number) => [
		...points.slice(start),
		...points.slice(0, start)
	];
	for (let i = 0; i < a.length; i++) {
		for (let j = 0; j < b.length; j++) {
			const [nextI, nextJ] = [(i + 1) % a.length, (j + 1) % b.length];
			if (!same(a[i], b[nextJ]) || !same(a[nextI], b[j])) continue;
			const joined = [...from(a, nextI), ...from(b, nextJ).slice(1, -1)];
			// Places where only the cut had put a point
			const area = Math.abs(areaOf(joined));
			return joined.filter((p, k) => {
				const [before, after] = [joined.at(k - 1)!, joined[(k + 1) % joined.length]];
				const isEnd = same(p, a[i]) || same(p, a[nextI]);
				return !isEnd || Math.abs(areaOf([before, p, after])) > area * 1e-4;
			});
		}
	}
	return null;
}

/** The direction in which the two halves lie, if the best cut is made. */
export function directionOf(points: Point[]): Direction {
	const box = getBBox(points);
	const [a, b] = (bestCut(points) ?? []).map(centreOf);
	if (!a || !b) return box.width > box.height ? 'horizontal' : 'vertical';
	return Math.abs(a.x - b.x) > Math.abs(a.y - b.y) ? 'horizontal' : 'vertical';
}

/**
 * The cut that is shortest for how much of the outline it takes off: the neck between joined
 * bubbles, or straight across the middle where there is none.
 */
function bestCut(points: Point[], direction?: Direction): [Point[], Point[]] | null {
	const lengths = points.map((a, i) => distance(a, points[(i + 1) % points.length]));
	const around = lengths.reduce((sum, length) => sum + length, 0);
	if (points.length < 3 || !around) return null;
	// Each edge gets an even number of steps, so its middle is one of them.
	const area = areaOf(points);
	const outline = points.flatMap((a, i) => {
		const b = points[(i + 1) % points.length];
		const turn = areaOf([points.at(i - 1)!, a, b]);
		const steps = 2 * Math.ceil((lengths[i] / around) * (STEPS / 2));
		return Array.from({ length: steps }, (_, step) => ({
			x: a.x + ((b.x - a.x) * step) / steps,
			y: a.y + ((b.y - a.y) * step) / steps,
			corner: step === 0,
			weight: step === 0 && turn * area < 0 ? INWARD : 1
		}));
	});
	const along = [0];
	outline.forEach((a, i) => along.push(along[i] + distance(a, outline[(i + 1) % outline.length])));
	const least = Math.abs(area) * LEAST_SHARE;
	const part = (from: number, to: number) =>
		(from < to
			? outline.slice(from, to + 1)
			: [...outline.slice(from), ...outline.slice(0, to + 1)]
		)
			.filter(({ corner }, i, all) => corner || i === 0 || i === all.length - 1)
			.map(({ x, y }) => ({ x, y }));

	let best: [Point[], Point[]] | null = null;
	let lowest = Infinity;
	for (let i = 0; i < outline.length; i++) {
		for (let j = i + 2; j < outline.length; j++) {
			const there = along[j] - along[i];
			const weight = outline[i].weight * outline[j].weight;
			const share =
				(weight * distance(outline[i], outline[j])) / Math.min(there, around - there);
			if (share >= lowest - 1e-9) continue;
			const halves: [Point[], Point[]] = [part(i, j), part(j, i)];
			if (halves.some((half) => Math.abs(areaOf(half)) < least)) continue;
			if (direction) {
				const [a, b] = halves.map(centreOf);
				const [across, down] = [Math.abs(a.x - b.x), Math.abs(a.y - b.y)];
				const [main, off] = direction === 'vertical' ? [down, across] : [across, down];
				if (off > main * MOST_SLANT) continue;
			}
			if (!isInside(points, outline[i], outline[j])) continue;
			[best, lowest] = [halves, share];
		}
	}
	return best;
}

/** For outlines that are too odd for a good cut. */
function cutInTheMiddle(points: Point[], direction: Direction): [Point[], Point[]] {
	if (direction === 'horizontal') {
		const flip = ({ x, y }: Point) => ({ x: y, y: x });
		const [a, b] = cutInTheMiddle(points.map(flip), 'vertical');
		return [a.map(flip), b.map(flip)];
	}
	const box = getBBox(points);
	const cut = box.y + box.height / 2;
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

const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);

/** Twice the area, with a sign for the direction the outline runs in. */
function areaOf(points: Point[]): number {
	return points.reduce((sum, a, i) => {
		const b = points[(i + 1) % points.length];
		return sum + a.x * b.y - b.x * a.y;
	}, 0);
}

/** Whether a straight cut from one place on the outline to another stays inside it. */
function isInside(points: Point[], from: Point, to: Point): boolean {
	for (let share = 0.05; share < 1; share += 0.1) {
		const x = from.x + (to.x - from.x) * share;
		const y = from.y + (to.y - from.y) * share;
		let inside = false;
		points.forEach((a, i) => {
			const b = points[(i + 1) % points.length];
			if (a.y <= y !== b.y <= y && crossing(a, b, y).x > x) inside = !inside;
		});
		if (!inside) return false;
	}
	return true;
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

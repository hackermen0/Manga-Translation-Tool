/** Cuts a bubble's outline in two, so text in each half keeps to the real shape. */
import type { Point } from '$lib/stores/EditorTypes';
import { getBBox } from './textLayout';

/** Top and bottom halves for `vertical`, left and right for `horizontal`. */
export function splitShape(
	points: Point[],
	direction: 'vertical' | 'horizontal'
): [Point[], Point[]] {
	if (direction === 'horizontal') {
		const flip = ({ x, y }: Point) => ({ x: y, y: x });
		const [left, right] = splitShape(points.map(flip), 'vertical');
		return [left.map(flip), right.map(flip)];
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

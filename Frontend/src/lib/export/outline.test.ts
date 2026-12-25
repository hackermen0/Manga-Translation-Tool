import { expect, it } from 'vitest';
import { DEFAULT_TYPESET_STYLE, type MangaBubble, type SfxStyle } from '$lib/stores/EditorTypes';
import { addPoint, removePoint } from './outline';

const outline = (...points: [number, number][]) =>
	({ id: 1, points: points.map(([x, y]) => ({ x, y })), ja_text: '', en_text: '' }) as MangaBubble;

it('adds a point on the side that was clicked, in order', () => {
	const square = () => outline([0, 0], [100, 0], [100, 100], [0, 100]);
	const bubble = square();
	expect(addPoint(bubble, { x: 97, y: 40 }, 8)).toBe(true);
	expect(bubble.points[2]).toEqual({ x: 100, y: 40 });
	expect(addPoint(bubble, { x: -5, y: 50 }, 8)).toBe(true); // between the last and the first
	expect(bubble.points[5]).toEqual({ x: 0, y: 50 });

	// Not in the middle of the bubble, or on top of a point.
	for (const at of [
		{ x: 50, y: 50 },
		{ x: 2, y: 1 }
	]) {
		const other = square();
		expect(addPoint(other, at, 8)).toBe(false);
		expect(other.points).toHaveLength(4);
	}
});

it('takes out one point, but always leaves a shape', () => {
	const bubble = outline([0, 0], [50, 0], [50, 50], [0, 50]);
	expect(removePoint(bubble, 1)).toBe(true);
	expect(bubble.points.map((p) => [p.x, p.y])).toEqual([
		[0, 0],
		[50, 50],
		[0, 50]
	]);
	expect(removePoint(bubble, 1)).toBe(false);
	expect(bubble.points).toHaveLength(3);
});

it('leaves the letters of a sound effect where they are on the page', () => {
	const bubble = outline([10, 20], [90, 40], [90, 90], [30, 90]);
	const sfx = { spine: [{ x: 5, y: 6, size: 10 }] } as SfxStyle;
	bubble.typeset = { ...DEFAULT_TYPESET_STYLE, sfx };
	removePoint(bubble, 0); // the corner is now at 30, 40
	expect(bubble.typeset.sfx?.spine).toEqual([{ x: -15, y: -14, size: 10 }]);
});

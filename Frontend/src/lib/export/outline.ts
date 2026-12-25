/** Changes to the outline of a bubble. */
import type { MangaBubble, Point } from '$lib/stores/EditorTypes';
import { getBBox } from './textLayout';

/**
 * Puts a point on the outline where it passes nearest to `at`, which leaves the shape as it is.
 * Returns false if that is further than `reach`, or if there is a point already.
 */
export function addPoint(bubble: MangaBubble, at: Point, reach: number): boolean {
	const { points } = bubble;
	const distance = (p: Point) => Math.hypot(p.x - at.x, p.y - at.y);
	if (points.some((p) => distance(p) < reach / 2)) return false;
	const nearest = points
		.map((a, i) => {
			const b = points[(i + 1) % points.length];
			const [dx, dy] = [b.x - a.x, b.y - a.y];
			const along = ((at.x - a.x) * dx + (at.y - a.y) * dy) / (dx * dx + dy * dy || 1);
			const t = Math.min(Math.max(along, 0), 1);
			return { after: i, x: a.x + t * dx, y: a.y + t * dy };
		})
		.reduce((best, spot) => (distance(spot) < distance(best) ? spot : best));
	if (distance(nearest) > reach) return false;
	points.splice(nearest.after + 1, 0, { x: nearest.x, y: nearest.y });
	return true;
}

/**
 * Takes one point out of the outline. Returns false for a triangle, which has none to spare.
 * The letters of a sound effect are placed from the outline's top left corner, so they are
 * moved back if that changes.
 */
export function removePoint(bubble: MangaBubble, index: number): boolean {
	if (bubble.points.length <= 3 || !bubble.points[index]) return false;
	const before = getBBox(bubble.points);
	bubble.points.splice(index, 1);
	const after = getBBox(bubble.points);
	const sfx = bubble.typeset?.sfx;
	if (sfx) {
		sfx.spine = sfx.spine.map((p) => ({
			...p,
			x: p.x + before.x - after.x,
			y: p.y + before.y - after.y
		}));
	}
	return true;
}

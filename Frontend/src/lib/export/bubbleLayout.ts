/** Lays out a bubble's text, letting captions over the artwork spread sideways. */
import {
	DEFAULT_TYPESET_STYLE,
	type MangaBubble,
	type Point,
	type TypesetStyle
} from '$lib/stores/EditorTypes';
import { getBBox, layoutLettering, normalFontSize, type Lettering } from './textLayout';

interface PageSize {
	width: number;
	height: number;
}

/** Furthest a caption may spread on each side, in normal letter sizes, and the steps tried. */
const MOST_SPREAD = 3;
const SPREAD_STEP = 0.5;
/** What a step must be worth, in share of the normal size. */
const STEP_COST = 0.04;
/** Small captions were small in the original too, so spreading makes them only a little larger. */
const MOST_GROWTH = 1.4;
const GROWN_SIZE = 0.75;

/**
 * Japanese captions stand in narrow columns, which English fits badly. Those over the
 * artwork, known by their border, have no bubble to stay in, so they may be wider.
 * Text sized by hand stays as it was unless asked for.
 */
export function maySpread(style: TypesetStyle): boolean {
	if (!style.outline || style.sfx || style.writingMode === 'vertical') return false;
	return style.spread ?? style.autoFit;
}

/** How far a caption can reach on each side before it meets a neighbour or the page's edge. */
export function roomBeside(bubble: MangaBubble, bubbles: MangaBubble[], page: PageSize) {
	const box = getBBox(bubble.points);
	const gap = normalFontSize(page) / 4;
	let left = box.x - gap;
	let right = page.width - box.x - box.width - gap;
	for (const other of bubbles) {
		if (other.id === bubble.id || other.points.length === 0) continue;
		const its = getBBox(other.points);
		if (its.y >= box.y + box.height || its.y + its.height <= box.y) continue;
		// Two captions share the space between them.
		const share = maySpread(other.typeset ?? DEFAULT_TYPESET_STYLE) ? 0.5 : 1;
		if (its.x + its.width / 2 < box.x + box.width / 2) {
			left = Math.min(left, (box.x - its.x - its.width) * share - gap);
		} else {
			right = Math.min(right, (its.x - box.x - box.width) * share - gap);
		}
	}
	// Below zero where a neighbour already reaches into the region.
	const least = -box.width / 4;
	return { left: Math.max(left, least), right: Math.max(right, least) };
}

/** The region made wider, and no taller than that, so the text doesn't copy a tall column. */
function widened(points: Point[], left: number, right: number): Point[] {
	const box = getBBox(points);
	const [from, to] = [box.x - left, box.x + box.width + right];
	const height = Math.min(box.height, to - from);
	const top = box.y + (box.height - height) / 2;
	return [
		{ x: from, y: top },
		{ x: to, y: top },
		{ x: to, y: top + height },
		{ x: from, y: top + height }
	];
}

/**
 * Where a bubble's text goes on the page. `bubbles` are all those on it, and `scale` is how
 * large automatic text is, from the user's settings.
 */
export function layoutBubble(
	bubble: MangaBubble,
	bubbles: MangaBubble[],
	page: PageSize,
	scale: number
): Lettering {
	const style = bubble.typeset ?? DEFAULT_TYPESET_STYLE;
	const normal = normalFontSize(page);
	const layOut = (points: Point[], upTo: number, scale = 1) =>
		layoutLettering(bubble.en_text, points, style, page, upTo, scale);
	if (!maySpread(style)) return layOut(bubble.points, normal, scale);
	const plain = layOut(bubble.points, normal);
	if (plain.pieces.length === 0) return plain;

	const room = roomBeside(bubble, bubbles, page);
	// How small the original was, which one long English word must not decide.
	const { fontSize } = layoutLettering(bubble.en_text, bubble.points, style, page, normal, 1, true);
	const largest = Math.max(
		fontSize,
		Math.floor(2 * Math.min(fontSize * MOST_GROWTH, normal * GROWN_SIZE)) / 2
	);
	// Large letters are good, and so are whole words and a block not much taller than wide.
	const worth = ({ fontSize, box, pieces }: Lettering) =>
		fontSize / normal +
		0.35 * Math.min(1, box.width / box.height) -
		0.15 * pieces.filter(({ text }) => /[^-]-$/.test(text)).length;
	let best = { points: bubble.points, upTo: normal, worth: worth(plain) };
	for (let step = 1; step * SPREAD_STEP <= MOST_SPREAD; step++) {
		const reach = step * SPREAD_STEP * normal;
		const left = Math.min(reach, room.left);
		const right = Math.min(reach, room.right);
		if (Math.max(left, right) < reach - SPREAD_STEP * normal) break; // no more room
		const points = widened(bubble.points, left, right);
		const value = worth(layOut(points, largest)) - step * STEP_COST;
		if (value > best.worth) best = { points, upTo: largest, worth: value };
	}
	return layOut(best.points, best.upTo, scale);
}

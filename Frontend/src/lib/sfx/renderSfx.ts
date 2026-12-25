/**
 * Draws an English sound effect in the measured style of the Japanese one.
 *
 * The editor and the export both use this, so they always show the same thing.
 */
import type { MangaBubble } from '$lib/stores/EditorTypes';
import { getBBox, toFontText } from '$lib/export/textLayout';
import { layoutSfx, type Letter } from './layout';
import { paintSfx } from './paint';

const SCALE = 3; // drawn larger than the page, to stay crisp when zoomed

export interface SfxImage {
	canvas: HTMLCanvasElement;
	/** Place and size on the page, in page pixels. */
	x: number;
	y: number;
	width: number;
	height: number;
}

function measureLetters(ctx: CanvasRenderingContext2D, text: string, font: string) {
	ctx.font = `200px "${font}", sans-serif`;
	const capital = ctx.measureText('H').actualBoundingBoxAscent || 140;
	const lines: Letter[][] = text.split('\n').map((line) =>
		[...line].map((char) => ({
			char,
			ratio: Math.max(ctx.measureText(char).width / capital, 0.15)
		}))
	);
	return { capital, lines };
}

export function renderSfx(bubble: MangaBubble): SfxImage | null {
	const style = bubble.typeset?.sfx;
	const typed = bubble.en_text
		?.trim()
		.replace(/[^\S\n]+/g, ' ')
		.replace(/ ?\n ?/g, '\n')
		.toUpperCase();
	if (!style || !typed) return null;
	const font = bubble.typeset!.fontFamily;
	const text = toFontText(typed, font);

	const canvas = document.createElement('canvas');
	const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
	const { capital, lines } = measureLetters(ctx, text, font);
	const box = getBBox(bubble.points);
	const placed = layoutSfx(lines, style, bubble.id).map((p) => ({
		...p,
		x: p.x + box.x,
		y: p.y + box.y
	}));
	if (placed.length === 0) return null;

	const margin = style.edge + 2 * style.outline + 4;
	const reach = placed.map((p) => Math.hypot(p.width, p.height) * 0.6 + margin);
	const x = Math.floor(Math.min(...placed.map((p, i) => p.x - reach[i])));
	const y = Math.floor(Math.min(...placed.map((p, i) => p.y - reach[i])));
	const width = Math.ceil(Math.max(...placed.map((p, i) => p.x + reach[i]))) - x;
	const height = Math.ceil(Math.max(...placed.map((p, i) => p.y + reach[i]))) - y;
	canvas.width = width * SCALE;
	canvas.height = height * SCALE;

	ctx.font = `200px "${font}", sans-serif`;
	ctx.textAlign = 'center';
	ctx.textBaseline = 'alphabetic';
	placed.forEach((p) => {
		ctx.setTransform(SCALE, 0, 0, SCALE, (p.x - x) * SCALE, (p.y - y) * SCALE);
		ctx.rotate(p.angle);
		ctx.scale(p.width / (p.ratio * capital), p.height / capital);
		ctx.fillText(p.char, 0, capital / 2);
	});

	const drawn = ctx.getImageData(0, 0, canvas.width, canvas.height);
	const cover = new Float32Array(canvas.width * canvas.height);
	for (let i = 0; i < cover.length; i++) cover[i] = drawn.data[i * 4 + 3] / 255;
	const shape = { width: canvas.width, height: canvas.height, cover };
	drawn.data.set(paintSfx(shape, style, SCALE, bubble.id, x, y));
	ctx.putImageData(drawn, 0, 0);
	return { canvas, x, y, width, height };
}

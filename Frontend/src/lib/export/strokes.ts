/** Replays the redrawing tools' saved strokes onto a full-resolution canvas. */
import type { Point, RedrawingStroke } from '$lib/stores/EditorTypes';
import { applyHealResult, findAutoSourceOffset, healPatch } from '$lib/stores/HealEngine';

/** The page the strokes are painted on, before any of them. All of one size. */
export interface StrokeSources {
	/** As scanned, for the restore brush. */
	original: HTMLCanvasElement;
	/** Pixels of the page with its lettering erased, for the healing brush. */
	clean: Uint8ClampedArray;
}

/**
 * Paints the strokes one after the other, so later ones cover earlier ones. The
 * editor and the export both use this, so they always show the same page.
 */
export function drawStrokes(
	ctx: CanvasRenderingContext2D,
	sources: StrokeSources,
	strokes: RedrawingStroke[]
) {
	for (const stroke of strokes) {
		if (stroke.points.length === 0) continue;
		if (stroke.type === 'restore') drawRestoreStroke(ctx, sources.original, stroke);
		else if (stroke.type === 'heal') drawHealStroke(ctx, sources.clean, stroke);
		else if (stroke.type === 'clone') drawCloneStroke(ctx, stroke);
		else drawLine(ctx, stroke, stroke.brushColor || '#ffffff');
	}
}

function drawLine(ctx: CanvasRenderingContext2D, stroke: RedrawingStroke, color: string) {
	ctx.beginPath();
	stroke.points.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
	ctx.lineWidth = stroke.brushSize;
	ctx.strokeStyle = color;
	ctx.lineCap = 'round';
	ctx.lineJoin = 'round';
	ctx.stroke();
}

/**
 * An empty canvas for painting strokes. Strokes read pixels back a lot; without the
 * hint, browsers move the canvas off the graphics card at some point, and the same
 * stroke then comes out slightly different.
 */
export function createStrokeCanvas(width: number, height: number): CanvasRenderingContext2D {
	const canvas = document.createElement('canvas');
	canvas.width = width;
	canvas.height = height;
	return canvas.getContext('2d', { willReadFrequently: true })!;
}

/** Paints the original page back through the brushed area. */
function drawRestoreStroke(
	ctx: CanvasRenderingContext2D,
	original: HTMLCanvasElement,
	stroke: RedrawingStroke
) {
	const mask = createStrokeCanvas(ctx.canvas.width, ctx.canvas.height);
	drawLine(mask, stroke, 'white');
	mask.globalCompositeOperation = 'source-in';
	mask.drawImage(original, 0, 0);
	ctx.drawImage(mask.canvas, 0, 0);
}

function drawHealStroke(
	ctx: CanvasRenderingContext2D,
	clean: Uint8ClampedArray,
	stroke: RedrawingStroke
) {
	const { width, height } = ctx.canvas;
	const pixels = ctx.getImageData(0, 0, width, height);
	const anchor = stroke.sourceMode === 'manual' ? stroke.sourceAnchor : null;
	const offset = anchor && {
		x: anchor.x - stroke.points[0].x,
		y: anchor.y - stroke.points[0].y
	};
	for (const point of stroke.points) {
		healAt(pixels, clean, point, offset ?? null, stroke.brushSize / 2, stroke.hardness ?? 0.75);
	}
	ctx.putImageData(pixels, 0, 0);
}

/**
 * Heals one dab of the brush in `pixels`, with texture taken from `offset` away, or
 * from the best match nearby without one. Returns whether anything was changed.
 */
export function healAt(
	pixels: ImageData,
	clean: Uint8ClampedArray,
	point: Point,
	offset: Point | null,
	radius: number,
	hardness: number
): boolean {
	const { width, height } = pixels;
	const size = Math.round(radius);
	let source = offset && { x: point.x + offset.x, y: point.y + offset.y };
	if (!source) {
		const [x, y] = [Math.round(point.x), Math.round(point.y)];
		const found = findAutoSourceOffset(clean, x, y, size, width, height);
		source = { x: found.sourceX, y: found.sourceY };
	}
	const sourceX = Math.max(radius + 1, Math.min(width - radius - 1, source.x));
	const sourceY = Math.max(radius + 1, Math.min(height - radius - 1, source.y));
	const result = healPatch(
		clean,
		pixels.data,
		sourceX,
		sourceY,
		point.x,
		point.y,
		size,
		hardness,
		width,
		height
	);
	if (result) applyHealResult(pixels.data, width, result);
	return !!result;
}

/** Copies pixels from a fixed offset, sampling the page as it was before the stroke. */
function drawCloneStroke(ctx: CanvasRenderingContext2D, stroke: RedrawingStroke) {
	const before = createStrokeCanvas(ctx.canvas.width, ctx.canvas.height);
	before.drawImage(ctx.canvas, 0, 0);
	const offset = { x: stroke.deltaX ?? 0, y: stroke.deltaY ?? 0 };
	for (const point of stroke.points) {
		cloneAt(ctx, before.canvas, point, offset, stroke.brushSize / 2);
	}
}

/** Stamps one round dab of `source`, taken from `offset` away. */
export function cloneAt(
	ctx: CanvasRenderingContext2D,
	source: HTMLCanvasElement,
	point: Point,
	offset: Point,
	radius: number
) {
	const [x, y, size] = [point.x - radius, point.y - radius, 2 * radius];
	ctx.save();
	ctx.beginPath();
	ctx.arc(point.x, point.y, radius, 0, Math.PI * 2);
	ctx.clip();
	ctx.drawImage(source, x + offset.x, y + offset.y, size, size, x, y, size, size);
	ctx.restore();
}

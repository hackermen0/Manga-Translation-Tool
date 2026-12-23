/** Replays the redrawing tools' saved strokes onto a full-resolution canvas. */
import type { RedrawingStroke } from '$lib/stores/EditorTypes';
import { applyHealResult, findAutoSourceOffset, healPatch } from '$lib/stores/HealEngine';

/**
 * Applies every stroke to `ctx`. Tools are applied in a fixed order (eraser,
 * restore, heal, clone) that matches the layering of the editor overlays.
 */
export function drawStrokes(
	ctx: CanvasRenderingContext2D,
	originalCtx: CanvasRenderingContext2D,
	strokes: RedrawingStroke[]
) {
	drawEraserStrokes(ctx, strokes);
	drawRestoreStrokes(ctx, originalCtx.canvas, strokes);
	drawHealStrokes(ctx, originalCtx, strokes);
	drawCloneStrokes(ctx, strokes);
}

function drawEraserStrokes(ctx: CanvasRenderingContext2D, strokes: RedrawingStroke[]) {
	const eraserStrokes = strokes.filter((s) => (s.type || 'eraser') === 'eraser');
	for (const stroke of eraserStrokes) {
		if (stroke.points.length < 1) continue;
		ctx.beginPath();
		ctx.moveTo(stroke.points[0].x, stroke.points[0].y);
		for (let i = 1; i < stroke.points.length; i++) {
			ctx.lineTo(stroke.points[i].x, stroke.points[i].y);
		}
		ctx.lineWidth = stroke.brushSize;
		ctx.strokeStyle = stroke.brushColor || '#ffffff';
		ctx.lineCap = 'round';
		ctx.lineJoin = 'round';
		ctx.stroke();
	}
}

/** Paints the original page back through the brushed area. */
function drawRestoreStrokes(
	ctx: CanvasRenderingContext2D,
	original: HTMLCanvasElement,
	strokes: RedrawingStroke[]
) {
	const { width, height } = original;
	const restoreStrokes = strokes.filter((s) => s.type === 'restore');
	if (restoreStrokes.length > 0) {
		const maskCanvas = document.createElement('canvas');
		maskCanvas.width = width;
		maskCanvas.height = height;
		const maskCtx = maskCanvas.getContext('2d')!;

		for (const stroke of restoreStrokes) {
			if (stroke.points.length < 1) continue;
			maskCtx.beginPath();
			maskCtx.moveTo(stroke.points[0].x, stroke.points[0].y);
			for (let i = 1; i < stroke.points.length; i++) {
				maskCtx.lineTo(stroke.points[i].x, stroke.points[i].y);
			}
			maskCtx.lineWidth = stroke.brushSize;
			maskCtx.strokeStyle = 'white';
			maskCtx.lineCap = 'round';
			maskCtx.lineJoin = 'round';
			maskCtx.stroke();
		}

		maskCtx.globalCompositeOperation = 'source-in';
		maskCtx.drawImage(original, 0, 0, width, height);

		ctx.drawImage(maskCanvas, 0, 0, width, height);
	}
}

function drawHealStrokes(
	ctx: CanvasRenderingContext2D,
	originalCtx: CanvasRenderingContext2D,
	strokes: RedrawingStroke[]
) {
	const { width, height } = originalCtx.canvas;
	const healStrokes = strokes.filter((s) => s.type === 'heal');
	if (healStrokes.length > 0) {
		const origData = originalCtx.getImageData(0, 0, width, height).data;
		const overlayImageData = ctx.getImageData(0, 0, width, height);
		const overlayData = overlayImageData.data;

		for (const stroke of healStrokes) {
			const radius = stroke.brushSize / 2;
			const hardness = stroke.hardness ?? 0.75;
			const sourceMode = stroke.sourceMode ?? 'auto';
			const sourceAnchor = stroke.sourceAnchor ?? null;

			for (const coords of stroke.points) {
				let sourceX: number;
				let sourceY: number;

				if (sourceMode === 'manual' && sourceAnchor) {
					const firstPoint = stroke.points[0];
					const offsetX = sourceAnchor.x - firstPoint.x;
					const offsetY = sourceAnchor.y - firstPoint.y;
					sourceX = coords.x + offsetX;
					sourceY = coords.y + offsetY;
				} else {
					const autoSource = findAutoSourceOffset(
						origData,
						Math.round(coords.x),
						Math.round(coords.y),
						Math.round(radius),
						width,
						height
					);
					sourceX = autoSource.sourceX;
					sourceY = autoSource.sourceY;
				}

				sourceX = Math.max(radius + 1, Math.min(width - radius - 1, sourceX));
				sourceY = Math.max(radius + 1, Math.min(height - radius - 1, sourceY));

				const result = healPatch(
					origData,
					overlayData,
					sourceX,
					sourceY,
					coords.x,
					coords.y,
					Math.round(radius),
					hardness,
					width,
					height
				);

				if (result) {
					applyHealResult(overlayImageData.data, width, result);
				}
			}
		}
		ctx.putImageData(overlayImageData, 0, 0);
	}
}

/** Copies pixels from a fixed offset, sampling the page as it was before each stroke. */
function drawCloneStrokes(ctx: CanvasRenderingContext2D, strokes: RedrawingStroke[]) {
	const { width, height } = ctx.canvas;
	const cloneStrokes = strokes.filter((s) => s.type === 'clone');
	for (const stroke of cloneStrokes) {
		if (stroke.points.length < 1) continue;
		const strokeDeltaX = stroke.deltaX ?? 0;
		const strokeDeltaY = stroke.deltaY ?? 0;
		const brushRadius = stroke.brushSize / 2;

		const cloneSourceCanvas = document.createElement('canvas');
		cloneSourceCanvas.width = width;
		cloneSourceCanvas.height = height;
		const cloneSourceCtx = cloneSourceCanvas.getContext('2d')!;
		cloneSourceCtx.drawImage(ctx.canvas, 0, 0);

		for (const coords of stroke.points) {
			ctx.save();
			ctx.beginPath();
			ctx.arc(coords.x, coords.y, brushRadius, 0, Math.PI * 2);
			ctx.clip();

			ctx.drawImage(
				cloneSourceCanvas,
				coords.x + strokeDeltaX - brushRadius,
				coords.y + strokeDeltaY - brushRadius,
				brushRadius * 2,
				brushRadius * 2,
				coords.x - brushRadius,
				coords.y - brushRadius,
				brushRadius * 2,
				brushRadius * 2
			);
			ctx.restore();
		}
	}
}

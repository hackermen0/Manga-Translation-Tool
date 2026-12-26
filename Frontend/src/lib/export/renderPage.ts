/** Composites a page (background, redrawing strokes, lettering) at full resolution. */
import { BACKEND_URL } from '$lib/config';
import { DEFAULT_TYPESET_STYLE, type MangaPage, type TypesetStyle } from '$lib/stores/EditorTypes';
import { renderSfx } from '$lib/sfx/renderSfx';
import { createStrokeCanvas, drawStrokes } from './strokes';
import { letteringSize } from '$lib/stores/LetteringSize.svelte';
import { layoutBubble } from './bubbleLayout';
import { fontOf, getBBox, KERNING, type LetteringPiece } from './textLayout';

/** How the finished page is combined with the original in the quality-check view. */
export type CompareView =
	| { mode: 'onion'; blendPercent: number }
	| { mode: 'split'; splitPercent: number };

/** Renders the finished page, or a comparison with the original if `compare` is given. */
export async function renderPageToCanvas(
	workspaceId: string | null,
	page: MangaPage,
	compare: CompareView | null = null
): Promise<HTMLCanvasElement> {
	const pageUrl = `/api/workspace/${workspaceId}/page/${page.pageId}`;
	const [originalImg, backgroundImg] = await Promise.all([
		fetchImage(`${pageUrl}/original-base64`),
		fetchImage(`${pageUrl}/inpainted-base64`),
		loadPageFonts(page)
	]);

	const width = originalImg.naturalWidth;
	const height = originalImg.naturalHeight;
	const base = createStrokeCanvas(width, height);
	base.drawImage(originalImg, 0, 0, width, height);

	const overlay = createStrokeCanvas(width, height);
	overlay.drawImage(backgroundImg, 0, 0, width, height);
	const clean = overlay.getImageData(0, 0, width, height).data;
	drawStrokes(overlay, { original: base.canvas, clean }, page.redrawingStrokes ?? []);
	await document.fonts.ready;
	drawLettering(overlay, page);

	if (compare?.mode === 'onion') {
		base.globalAlpha = compare.blendPercent / 100;
	} else if (compare?.mode === 'split') {
		const splitX = (compare.splitPercent / 100) * width;
		base.beginPath();
		base.rect(splitX, 0, width - splitX, height);
		base.clip();
	}
	base.drawImage(overlay.canvas, 0, 0, width, height);
	return base.canvas;
}

/** Images arrive as base64 so the canvas is never tainted by another origin. */
async function fetchImage(endpoint: string): Promise<HTMLImageElement> {
	const res = await fetch(`${BACKEND_URL}${endpoint}`);
	if (!res.ok) throw new Error(`Failed to fetch image data from ${endpoint}`);
	const { base64 } = await res.json();
	return new Promise((resolve, reject) => {
		const img = new Image();
		img.onload = () => resolve(img);
		img.onerror = () => reject(new Error(`Failed to load image: ${endpoint}`));
		img.src = base64;
	});
}

/** Fonts must be ready before measuring, otherwise text is laid out with a fallback. */
async function loadPageFonts(page: MangaPage): Promise<void> {
	const fonts = page.bubbles
		.filter((bubble) => bubble.en_text?.trim())
		.map((bubble) => {
			const font = fontOf(bubble.typeset ?? DEFAULT_TYPESET_STYLE, 16);
			return document.fonts.load(font).catch((err) => {
				console.warn(`Failed to pre-load font: ${font}`, err);
			});
		});
	await Promise.all(fonts);
}

function drawLettering(ctx: CanvasRenderingContext2D, page: MangaPage) {
	if (page.bubbles) {
		for (const bubble of page.bubbles) {
			if (!bubble.en_text?.trim()) continue;

			const style = bubble.typeset ?? DEFAULT_TYPESET_STYLE;
			const bbox = getBBox(bubble.points);
			if (bbox.width <= 0 || bbox.height <= 0) continue;

			if (style.sfx) {
				const sfx = renderSfx(bubble);
				if (sfx) {
					ctx.imageSmoothingQuality = 'high';
					ctx.drawImage(
						sfx.canvas,
						sfx.x + (style.offsetX ?? 0),
						sfx.y + (style.offsetY ?? 0),
						sfx.width,
						sfx.height
					);
				}
				continue;
			}

			const { width, height } = ctx.canvas;
			const { fontSize, pieces } = layoutBubble(
				bubble,
				page.bubbles,
				{ width, height },
				letteringSize.scale
			);
			ctx.save();
			ctx.font = fontOf(style, fontSize);
			ctx.fontKerning = KERNING;
			ctx.letterSpacing = `${style.letterSpacing ?? 0}px`;
			drawPieces(ctx, pieces, style);
			ctx.restore();
		}
	}
}

/** Draws every border before any letter, so no border covers a neighbouring line. */
export function drawPieces(
	ctx: CanvasRenderingContext2D,
	pieces: LetteringPiece[],
	style: TypesetStyle
) {
	if (style.outline) {
		// Centred on the letter's edge, like the editor's -webkit-text-stroke.
		ctx.lineWidth = style.outlineWidth ?? 2;
		ctx.strokeStyle = style.outlineColor ?? '#ffffff';
		ctx.lineJoin = 'round';
		ctx.lineCap = 'round';
		for (const { text, x, y } of pieces) ctx.strokeText(text, x, y);
	}
	ctx.fillStyle = style.fontColor;
	for (const { text, x, y } of pieces) ctx.fillText(text, x, y);
}

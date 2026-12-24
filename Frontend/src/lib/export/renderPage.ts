/** Composites a page (background, redrawing strokes, lettering) at full resolution. */
import { BACKEND_URL } from '$lib/config';
import { DEFAULT_TYPESET_STYLE, type MangaPage } from '$lib/stores/EditorTypes';
import { renderSfx } from '$lib/sfx/renderSfx';
import { drawStrokes } from './strokes';
import { autoFitFontSize, getBBox, getTextLayout } from './textLayout';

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
	const base = createCanvas(width, height);
	base.drawImage(originalImg, 0, 0, width, height);

	const overlay = createCanvas(width, height);
	overlay.drawImage(backgroundImg, 0, 0, width, height);
	drawStrokes(overlay, base, page.redrawingStrokes ?? []);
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

function createCanvas(width: number, height: number): CanvasRenderingContext2D {
	const canvas = document.createElement('canvas');
	canvas.width = width;
	canvas.height = height;
	return canvas.getContext('2d')!;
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
			const style = bubble.typeset ?? DEFAULT_TYPESET_STYLE;
			const italic = style.fontStyle === 'italic' ? 'italic ' : '';
			const bold = style.fontWeight === 'bold' || style.fontWeight === 700 ? 'bold ' : '';
			const font = `${italic}${bold}16px "${style.fontFamily}"`;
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

			const computedFontSize = style.autoFit
				? autoFitFontSize(bubble.en_text, bbox.width, bbox.height, style)
				: style.fontSize;

			const padding = Math.min(bbox.width, bbox.height) * 0.1;
			const isVertical = style.writingMode === 'vertical';

			const startX = bbox.x + (style.offsetX ?? 0);
			const startY = bbox.y + (style.offsetY ?? 0);

			const layout = getTextLayout(
				bubble.en_text,
				bbox.width,
				bbox.height,
				style,
				computedFontSize
			);

			ctx.save();

			// Configure font
			const fontStylePart = style.fontStyle === 'italic' ? 'italic ' : '';
			const fontWeightPart = style.fontWeight === 'bold' || style.fontWeight === 700 ? 'bold ' : '';
			ctx.font = `${fontStylePart}${fontWeightPart}${computedFontSize}px "${style.fontFamily}", "Comic Neue", "Comic Sans MS", sans-serif`;

			if (style.letterSpacing !== undefined) {
				// @ts-ignore
				ctx.letterSpacing = `${style.letterSpacing}px`;
			}

			if (isVertical) {
				ctx.textBaseline = 'top';
				ctx.textAlign = 'left';

				for (const charObj of layout.chars) {
					if (charObj.char.trim() === '') continue; // Skip space

					const drawX = startX + charObj.x;
					const drawY = startY + charObj.y;

					if (style.outline) {
						ctx.lineWidth = (style.outlineWidth ?? 2) * 2;
						ctx.strokeStyle = style.outlineColor ?? '#ffffff';
						ctx.lineJoin = 'round';
						ctx.lineCap = 'round';
						ctx.strokeText(charObj.char, drawX, drawY);
					}
					ctx.fillStyle = style.fontColor;
					ctx.fillText(charObj.char, drawX, drawY);
				}
			} else {
				ctx.textBaseline = 'top';
				ctx.textAlign = style.textAlign || 'center';

				for (const line of layout.lines) {
					let x = startX + bbox.width / 2;
					if (style.textAlign === 'left') {
						x = startX + padding;
					} else if (style.textAlign === 'right') {
						x = startX + bbox.width - padding;
					}

					const drawY = startY + line.y;

					if (style.outline) {
						ctx.lineWidth = (style.outlineWidth ?? 2) * 2;
						ctx.strokeStyle = style.outlineColor ?? '#ffffff';
						ctx.lineJoin = 'round';
						ctx.lineCap = 'round';
						ctx.strokeText(line.text.trim(), x, drawY);
					}
					ctx.fillStyle = style.fontColor;
					ctx.fillText(line.text.trim(), x, drawY);
				}
			}

			ctx.restore();
		}
	}
}

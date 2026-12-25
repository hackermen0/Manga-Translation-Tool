/**
 * Fits and lays out translated text inside a bubble's bounding box.
 *
 * Line breaks are measured with an off-screen DOM element styled like
 * TypesettingOverlay, so exported pages wrap exactly as they do in the editor.
 */
import type { Point, TypesetStyle } from '$lib/stores/EditorTypes';

export interface TextLayoutLine {
	text: string;
	y: number;
}

export interface TextLayoutChar {
	char: string;
	x: number;
	y: number;
}

export interface TextLayoutResult {
	lines: TextLayoutLine[];
	chars: TextLayoutChar[];
}

export function getBBox(points: Point[]) {
	if (!points || points.length === 0) return { x: 0, y: 0, width: 0, height: 0 };
	const xs = points.map((p) => p.x);
	const ys = points.map((p) => p.y);
	const minX = Math.min(...xs);
	const minY = Math.min(...ys);
	const maxX = Math.max(...xs);
	const maxY = Math.max(...ys);
	return {
		x: minX,
		y: minY,
		width: maxX - minX,
		height: maxY - minY
	};
}

/**
 * The characters to draw so that `text` looks right in the given font.
 *
 * Komika Hands draws a double quote for the straight apostrophe, but has a proper
 * curly one. Everything that measures or draws lettering must go through this.
 */
export function toFontText(text: string, fontFamily: string): string {
	return fontFamily === 'Komika Hands' ? text.replaceAll("'", '\u2019') : text;
}

/** Largest font size at which the text fits its bubble without splitting a word. */
export function autoFitFontSize(
	text: string,
	boxWidth: number,
	boxHeight: number,
	style: TypesetStyle
): number {
	if (!text.trim() || boxWidth <= 0 || boxHeight <= 0) return 12;
	const canvas = document.createElement('canvas');
	const ctx = canvas.getContext('2d')!;
	const padding = Math.min(boxWidth, boxHeight) * 0.1;
	const availW = boxWidth - padding * 2;
	const availH = boxHeight - padding * 2;
	if (availW <= 0 || availH <= 0) return 8;

	const isVertical = style.writingMode === 'vertical';
	// Slack for the sub-pixel rounding browsers apply when the page is zoomed.
	const limitLength = (isVertical ? availH : availW) * 0.96;
	const limitThickness = isVertical ? availW : availH;

	// Lettering is always drawn in capitals, which are wider than the typed text.
	const words = toFontText(text, style.fontFamily).trim().toUpperCase().split(/\s+/);
	ctx.letterSpacing = `${style.letterSpacing ?? 0}px`;

	let lo = 6;
	let hi = Math.min(boxWidth, boxHeight);
	let bestSize = lo;
	for (let iter = 0; iter < 20; iter++) {
		const mid = Math.floor((lo + hi) / 2);
		if (mid <= lo) break;
		const fontStr = `${style.fontStyle === 'italic' ? 'italic ' : ''}${style.fontWeight === 'bold' || style.fontWeight === 700 ? 'bold ' : ''}${mid}px "${style.fontFamily}", sans-serif`;
		ctx.font = fontStr;
		// Word-wrap the text
		const lines: string[] = [];
		let currentLine = '';
		for (const word of words) {
			const testLine = currentLine ? `${currentLine} ${word}` : word;
			const metrics = ctx.measureText(testLine);
			if (metrics.width > limitLength && currentLine) {
				lines.push(currentLine);
				currentLine = word;
			} else {
				currentLine = testLine;
			}
		}
		if (currentLine) lines.push(currentLine);
		const totalThickness = lines.length * mid * style.lineHeight;
		if (
			totalThickness <= limitThickness &&
			lines.every((l) => ctx.measureText(l).width <= limitLength)
		) {
			bestSize = mid;
			lo = mid;
		} else {
			hi = mid;
		}
	}
	return bestSize;
}

function escapeHtml(text: string): string {
	return text
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;')
		.replace(/'/g, '&#039;');
}

export function tokenizeText(text: string): string[] {
	const words = text.split(/(\s+)/);
	const tokens: string[] = [];
	for (const word of words) {
		if (word.trim() === '') {
			tokens.push(word);
		} else {
			if (word.includes('-')) {
				const parts = word.split('-');
				for (let i = 0; i < parts.length; i++) {
					const isLast = i === parts.length - 1;
					tokens.push(parts[i] + (isLast ? '' : '-'));
				}
			} else {
				tokens.push(word);
			}
		}
	}
	return tokens;
}

/** The parts of a word on each line, as the browser broke it, with their top edges. */
function splitWhereWrapped(span: HTMLElement): { text: string; top: number }[] {
	const text = span.textContent || '';
	const whole = [{ text, top: span.getBoundingClientRect().top }];
	const node = span.firstChild;
	if (!node || !text.trim() || span.getClientRects().length < 2) return whole;

	const parts: { text: string; top: number }[] = [];
	const range = document.createRange();
	let start = 0;
	for (const char of text) {
		range.setStart(node, start);
		range.setEnd(node, (start += char.length));
		const { top } = range.getBoundingClientRect();
		const last = parts.at(-1);
		if (last && Math.abs(last.top - top) < 1) last.text += char;
		else parts.push({ text: char, top });
	}
	return parts;
}

export function getTextLayout(
	text: string,
	boxWidth: number,
	boxHeight: number,
	style: TypesetStyle,
	computedFontSize: number
): TextLayoutResult {
	const padding = Math.min(boxWidth, boxHeight) * 0.1;

	const container = document.createElement('div');
	container.style.position = 'absolute';
	container.style.visibility = 'hidden';
	container.style.left = '-9999px';
	container.style.top = '-9999px';
	container.style.width = `${boxWidth}px`;
	container.style.height = `${boxHeight}px`;
	container.style.padding = `${padding}px`;
	container.style.border = '1px solid transparent'; // the editor's frame takes up room too
	container.style.boxSizing = 'border-box';
	container.style.display = 'flex';
	container.style.alignItems = 'center';
	container.style.justifyContent = 'center';
	container.style.overflow = 'hidden';

	const textDiv = document.createElement('div');
	textDiv.style.fontFamily = `'${style.fontFamily}', 'Comic Neue', 'Comic Sans MS', sans-serif`;
	textDiv.style.fontSize = `${computedFontSize}px`;
	textDiv.style.fontWeight = String(style.fontWeight);
	textDiv.style.fontStyle = style.fontStyle ?? 'normal';
	textDiv.style.writingMode = style.writingMode === 'vertical' ? 'vertical-rl' : 'horizontal-tb';
	textDiv.style.textOrientation = style.writingMode === 'vertical' ? 'upright' : 'mixed';
	textDiv.style.textAlign = style.textAlign || 'center';
	textDiv.style.lineHeight = String(style.lineHeight);
	textDiv.style.letterSpacing = `${style.letterSpacing}px`;
	textDiv.style.wordBreak = 'break-word';
	textDiv.style.overflowWrap = 'break-word';
	textDiv.style.whiteSpace = 'pre-wrap';
	textDiv.style.width = '100%';
	textDiv.style.textTransform = 'uppercase';

	const isVertical = style.writingMode === 'vertical';
	const uppercaseText = toFontText(text, style.fontFamily).toUpperCase();
	let html = '';

	if (isVertical) {
		for (let i = 0; i < uppercaseText.length; i++) {
			const char = uppercaseText[i];
			if (char === '\n') {
				html += '<span data-newline="true"><br/></span>';
			} else if (char === ' ') {
				html += '<span data-space="true">&nbsp;</span>';
			} else {
				html += `<span>${escapeHtml(char)}</span>`;
			}
		}
	} else {
		const tokens = tokenizeText(uppercaseText);
		for (const token of tokens) {
			if (token.includes('\n')) {
				const subparts = token.split('\n');
				for (let i = 0; i < subparts.length; i++) {
					if (i > 0) {
						html += '<span data-newline="true"><br/></span>';
					}
					if (subparts[i]) {
						html += `<span>${escapeHtml(subparts[i])}</span>`;
					}
				}
			} else if (token.trim() === '') {
				html += `<span data-space="true">${token}</span>`;
			} else {
				html += `<span>${escapeHtml(token)}</span>`;
			}
		}
	}

	textDiv.innerHTML = html;
	container.appendChild(textDiv);
	document.body.appendChild(container);

	const spans = textDiv.querySelectorAll('span');
	const containerRect = container.getBoundingClientRect();

	const linesMap = new Map<number, { text: string; spanTops: number[] }>();
	const chars: TextLayoutChar[] = [];

	// Group horizontal lines by their top coordinate (using a tolerance of 5px)
	const getGroupKey = (coord: number) => {
		for (const key of linesMap.keys()) {
			if (Math.abs(key - coord) < 5) {
				return key;
			}
		}
		return coord;
	};

	let currentLineKey = -1;

	for (const span of spans) {
		if (span.getAttribute('data-newline') === 'true') {
			currentLineKey = -1;
			continue;
		}

		const rect = span.getBoundingClientRect();
		const x = rect.left - containerRect.left;
		const y = rect.top - containerRect.top;
		const charVal = span.textContent || '';

		if (isVertical) {
			chars.push({ char: charVal, x, y });
		} else {
			for (const part of splitWhereWrapped(span)) {
				const groupKey = getGroupKey(part.top);
				if (currentLineKey === -1 || Math.abs(groupKey - currentLineKey) >= 5) {
					currentLineKey = groupKey;
				}

				if (!linesMap.has(currentLineKey)) {
					linesMap.set(currentLineKey, { text: '', spanTops: [] });
				}
				const lineObj = linesMap.get(currentLineKey)!;
				lineObj.text += part.text;
				lineObj.spanTops.push(part.top - containerRect.top);
			}
		}
	}

	document.body.removeChild(container);

	const lines: TextLayoutLine[] = [];
	if (!isVertical) {
		const sortedKeys = Array.from(linesMap.keys()).sort((a, b) => a - b);
		for (const key of sortedKeys) {
			const lineObj = linesMap.get(key)!;
			const avgY = lineObj.spanTops.reduce((sum, val) => sum + val, 0) / lineObj.spanTops.length;
			lines.push({
				text: lineObj.text,
				y: avgY
			});
		}
	}

	return { lines, chars };
}

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
	DEFAULT_TYPESET_STYLE,
	type MangaBubble,
	type TypesetStyle
} from '$lib/stores/EditorTypes';
import { layoutBubble, maySpread, roomBeside } from './bubbleLayout';
import { layoutLettering } from './textLayout';

const PAGE = { width: 1128, height: 800 };
const CAPTION: TypesetStyle = { ...DEFAULT_TYPESET_STYLE, letterSpacing: 0, outline: true };

function region(
	id: number,
	[x, y, width, height]: number[],
	en_text = '',
	typeset: TypesetStyle = { ...DEFAULT_TYPESET_STYLE }
): MangaBubble {
	const points = [
		{ x, y },
		{ x: x + width, y },
		{ x: x + width, y: y + height },
		{ x, y: y + height }
	];
	return { id, points, ja_text: '', en_text, typeset };
}

describe('maySpread', () => {
	it('is for captions only, unless set by hand', () => {
		expect(maySpread(CAPTION)).toBe(true);
		expect(maySpread(DEFAULT_TYPESET_STYLE)).toBe(false);
		expect(maySpread({ ...CAPTION, writingMode: 'vertical' })).toBe(false);
		expect(maySpread({ ...CAPTION, spread: false })).toBe(false);
		expect(maySpread({ ...CAPTION, autoFit: false })).toBe(false);
		expect(maySpread({ ...CAPTION, autoFit: false, spread: true })).toBe(true);
	});
});

describe('roomBeside', () => {
	const caption = region(1, [500, 100, 50, 200], '', CAPTION);

	it('stops before neighbours and the edge of the page', () => {
		const bubble = region(2, [400, 150, 60, 60]);
		expect(roomBeside(caption, [caption, bubble], PAGE)).toEqual({ left: 36, right: 574 });
	});

	it('shares the space between two captions', () => {
		const other = region(2, [650, 150, 50, 60], '', CAPTION);
		expect(roomBeside(caption, [caption, other], PAGE).right).toBe(46);
	});

	it('gives way to a neighbour that reaches into the region', () => {
		const bubble = region(2, [545, 150, 60, 60]);
		expect(roomBeside(caption, [caption, bubble], PAGE).right).toBe(-9);
	});

	it('ignores what is above or below', () => {
		const above = region(2, [460, 0, 60, 90]);
		expect(roomBeside(caption, [caption, above], PAGE).left).toBe(496);
	});
});

describe('layoutBubble', () => {
	/** Canvas stand-in: every letter is 0.6em wide and capitals are 0.7em high. */
	beforeEach(() => {
		const ctx = {
			font: '',
			measureText: (text: string) => {
				const size = parseFloat(ctx.font.match(/([\d.]+)px/)![1]);
				return { width: text.length * 0.6 * size, actualBoundingBoxAscent: 0.7 * size };
			}
		};
		vi.stubGlobal('document', { createElement: () => ({ getContext: () => ctx }) });
	});
	afterEach(() => vi.unstubAllGlobals());

	const text = 'But has it ever been like this before?';
	const narrow = [500, 100, 36, 277];

	it('makes a caption in a narrow column wider, larger and with fewer lines', () => {
		const plain = layoutBubble(region(1, narrow, text, { ...CAPTION, spread: false }), [], PAGE, 1);
		const wide = layoutBubble(region(1, narrow, text, CAPTION), [], PAGE, 1);
		expect(wide.fontSize).toBeGreaterThan(1.2 * plain.fontSize);
		expect(wide.fontSize).toBeLessThanOrEqual(1.4 * plain.fontSize);
		expect(wide.pieces.length).toBeLessThan(plain.pieces.length);
		expect(wide.box.x + wide.box.width / 2).toBeCloseTo(518);
	});

	it('spreads a caption the same way at every size', () => {
		const caption = region(1, narrow, text, CAPTION);
		const [full, less] = [1, 0.8].map((scale) => layoutBubble(caption, [], PAGE, scale));
		expect(less.fontSize).toBeLessThan(full.fontSize);
		expect(less.pieces.map((p) => p.text)).toEqual(full.pieces.map((p) => p.text));
	});

	it('never runs into a bubble', () => {
		const caption = region(1, narrow, text, CAPTION);
		const bubbles = [caption, region(2, [560, 100, 90, 200]), region(3, [380, 200, 100, 90])];
		const { box } = layoutBubble(caption, bubbles, PAGE, 1);
		expect(box.x).toBeGreaterThanOrEqual(480);
		expect(box.x + box.width).toBeLessThanOrEqual(560);
	});

	it('leaves a caption alone that already looks good, and all other text', () => {
		const roomy = region(1, [500, 100, 200, 100], 'So happy', CAPTION);
		const speech = region(2, narrow, text);
		for (const bubble of [roomy, speech]) {
			expect(layoutBubble(bubble, [], PAGE, 1)).toEqual(
				layoutLettering(bubble.en_text, bubble.points, bubble.typeset!, PAGE)
			);
		}
	});
});

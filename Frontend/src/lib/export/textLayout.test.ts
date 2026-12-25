import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_TYPESET_STYLE, type TypesetStyle } from '$lib/stores/EditorTypes';
import { drawPieces } from './renderPage';
import { autoFitFontSize, getBBox, toFontText, tokenizeText } from './textLayout';

describe('getBBox', () => {
	it('encloses every point of the bubble', () => {
		const points = [
			{ x: 30, y: 5 },
			{ x: 10, y: 40 },
			{ x: 60, y: 25 }
		];
		expect(getBBox(points)).toEqual({ x: 10, y: 5, width: 50, height: 35 });
	});

	it('is empty when there are no points', () => {
		expect(getBBox([])).toEqual({ x: 0, y: 0, width: 0, height: 0 });
	});
});

describe('tokenizeText', () => {
	it('allows line breaks at spaces and after hyphens', () => {
		expect(tokenizeText('AISAKA-SAN IS HERE')).toEqual(['AISAKA-', 'SAN', ' ', 'IS', ' ', 'HERE']);
	});

	it('never loses characters', () => {
		const text = 'WAIT--  what?\nNo - way';
		expect(tokenizeText(text).join('')).toBe(text);
	});
});

describe('toFontText', () => {
	it('avoids the Komika Hands apostrophe that looks like a double quote', () => {
		expect(toFontText("IT'S 'EM", 'Komika Hands')).toBe('IT\u2019S \u2019EM');
	});

	it('leaves other fonts alone', () => {
		expect(toFontText("IT'S", 'CC Wild Words')).toBe("IT'S");
	});
});

describe('drawPieces', () => {
	const pieces = [
		{ text: 'DID YOU', x: 5, y: 0 },
		{ text: 'SNACK?', x: 5, y: 8 }
	];

	function draw(style: Partial<TypesetStyle>) {
		const calls: string[] = [];
		const ctx = {
			lineWidth: 0,
			strokeText: (text: string) => calls.push(`border ${text}`),
			fillText: (text: string) => calls.push(`letters ${text}`)
		};
		drawPieces(ctx as unknown as CanvasRenderingContext2D, pieces, {
			...DEFAULT_TYPESET_STYLE,
			...style
		});
		return { calls, lineWidth: ctx.lineWidth };
	}

	it('never draws a border over letters', () => {
		const { calls, lineWidth } = draw({ outline: true, outlineWidth: 4 });
		expect(calls).toEqual([
			'border DID YOU',
			'border SNACK?',
			'letters DID YOU',
			'letters SNACK?'
		]);
		expect(lineWidth).toBe(4); // as thick as the editor draws it
	});

	it('draws only letters when there is no border', () => {
		expect(draw({ outline: false }).calls).toEqual(['letters DID YOU', 'letters SNACK?']);
	});
});

describe('autoFitFontSize', () => {
	/** Canvas stand-in: capitals are 0.8em wide, lowercase 0.4em, plus letter spacing. */
	function stubCanvas() {
		const ctx = {
			font: '',
			letterSpacing: '0px',
			measureText: (text: string) => {
				const size = parseFloat(ctx.font.match(/(\d+)px/)![1]);
				const em = [...text].reduce((sum, c) => sum + (c !== c.toLowerCase() ? 0.8 : 0.4), 0);
				return { width: em * size + text.length * parseFloat(ctx.letterSpacing) };
			}
		};
		vi.stubGlobal('document', { createElement: () => ({ getContext: () => ctx }) });
	}
	afterEach(() => vi.unstubAllGlobals());

	it('leaves room for the longest word in capitals', () => {
		stubCanvas();
		const style = { ...DEFAULT_TYPESET_STYLE, letterSpacing: 2 };
		const size = autoFitFontSize('clack', 100, 100, style);
		const wordWidth = 5 * 0.8 * size + 5 * 2;
		expect(wordWidth).toBeLessThanOrEqual(80);
		expect(size).toBeGreaterThan(12);
	});

	it('shrinks long text to fit the height', () => {
		stubCanvas();
		const short = autoFitFontSize('hey', 120, 120, DEFAULT_TYPESET_STYLE);
		const long = autoFitFontSize('hey '.repeat(20), 120, 120, DEFAULT_TYPESET_STYLE);
		expect(long).toBeLessThan(short);
	});
});

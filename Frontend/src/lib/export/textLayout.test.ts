import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_TYPESET_STYLE } from '$lib/stores/EditorTypes';
import { autoFitFontSize, getBBox, tokenizeText } from './textLayout';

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

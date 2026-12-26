import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_TYPESET_STYLE, type TypesetStyle } from '$lib/stores/EditorTypes';
import { drawPieces } from './renderPage';
import { directionOf, rejoin, splitInTwo, splitShape } from './splitShape';
import { getBBox, layoutLettering, normalFontSize, splitText, toFontText } from './textLayout';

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

describe('splitText', () => {
	const texts = (text: string, at: 'words' | 'hyphens' | 'syllables') =>
		splitText(text, at).map((p) => p.text);

	it('allows line breaks at spaces and after hyphens', () => {
		expect(splitText('AISAKA-SAN IS', 'hyphens')).toEqual([
			{ text: 'AISAKA-', then: 'hyphen' },
			{ text: 'SAN', then: 'space' },
			{ text: 'IS', then: 'newline' }
		]);
		expect(texts('AISAKA-SAN IS', 'words')).toEqual(['AISAKA-SAN', 'IS']);
	});

	it('keeps dashes with the word before them', () => {
		expect(texts('WAIT-- H-.. -NO', 'hyphens')).toEqual(['WAIT--', 'H-..', '-NO']);
	});

	it('keeps a stutter in one piece', () => {
		expect(texts('W-WHY... TH-THAT ...U-UH', 'hyphens')).toEqual([
			'W-WHY...',
			'TH-THAT',
			'...U-UH'
		]);
		expect(texts('H-WHOA B-BUT-NO', 'syllables')).toEqual(['H-WHOA', 'B-BUT-', 'NO']);
		expect(texts('EX-GIRL HA-HA-HA 1-CHOME', 'hyphens')).toEqual([
			'EX-',
			'GIRL',
			'HA-',
			'HA-',
			'HA',
			'1-',
			'CHOME'
		]);
	});

	it('splits long words between syllables only', () => {
		expect(texts('BECAUSE NERVOUS?!', 'syllables')).toEqual(['BE', 'CAUSE', 'NER', 'VOUS?!']);
		expect(texts('PRETTY BEFORE WHAT', 'syllables')).toEqual(['PRETTY', 'BEFORE', 'WHAT']);
	});

	it('splits long rows of marks', () => {
		expect(texts('HAPPY~~~...!!', 'syllables')).toEqual(['HAPPY~~~', '...!!']);
		expect(texts('HEHE...?', 'syllables')).toEqual(['HEHE...?']);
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
		expect(calls).toEqual(['border DID YOU', 'border SNACK?', 'letters DID YOU', 'letters SNACK?']);
		expect(lineWidth).toBe(4); // as thick as the editor draws it
	});

	it('draws only letters when there is no border', () => {
		expect(draw({ outline: false }).calls).toEqual(['letters DID YOU', 'letters SNACK?']);
	});
});

describe('normalFontSize', () => {
	it('is the same for a page, a spread and a long strip of that width', () => {
		expect(normalFontSize({ width: 564, height: 800 })).toBe(16);
		expect(normalFontSize({ width: 1128, height: 800 })).toBe(16);
		expect(normalFontSize({ width: 552, height: 9000 })).toBe(16);
	});
});

describe('layoutLettering', () => {
	const page = { width: 1128, height: 800 };
	const box = (width: number, height: number) => [
		{ x: 0, y: 0 },
		{ x: width, y: 0 },
		{ x: width, y: height },
		{ x: 0, y: height }
	];
	const oval = (width: number, height: number) =>
		Array.from({ length: 24 }, (_, i) => ({
			x: (width / 2) * (1 + Math.cos((i * Math.PI) / 12)),
			y: (height / 2) * (1 + Math.sin((i * Math.PI) / 12))
		}));
	const style = { ...DEFAULT_TYPESET_STYLE, letterSpacing: 0 };
	const lines = (l: { pieces: { text: string }[] }) => l.pieces.map((p) => p.text);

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

	it('does not blow short text up in a big bubble', () => {
		expect(layoutLettering('Akkun!', oval(300, 300), style, page).fontSize).toBe(16);
	});

	it('shrinks long text until all of it is inside the shape', () => {
		const shape = oval(100, 100);
		const text = 'you always look great but still';
		const { fontSize, pieces } = layoutLettering(text, shape, style, page);
		expect(fontSize).toBeLessThan(16);
		expect(lines({ pieces }).join(' ')).toBe(text.toUpperCase());
		for (const { text, x, y } of pieces) {
			for (const px of [x, x + text.length * 0.6 * fontSize]) {
				for (const py of [y, y - 0.7 * fontSize]) {
					expect(((px - 50) / 50) ** 2 + ((py - 50) / 50) ** 2).toBeLessThan(1);
				}
			}
		}
	});

	it('leaves more space on every side when scaled, with the same lines', () => {
		const shape = oval(100, 100);
		const text = 'you always look great but still';
		const full = layoutLettering(text, shape, style, page);
		const less = layoutLettering(text, shape, style, page, undefined, 0.8);
		expect(less.fontSize).toBeCloseTo(0.8 * full.fontSize, 0);
		expect(lines(less)).toEqual(lines(full));
		const edges = ({ box }: typeof full) => [
			box.x,
			box.y,
			100 - box.x - box.width,
			100 - box.y - box.height
		];
		edges(less).forEach((space, i) => expect(space).toBeGreaterThan(edges(full)[i] + 2));
	});

	it('scales automatic text only, and never until it is hard to read', () => {
		const hand = { ...style, autoFit: false, fontSize: 30 };
		expect(layoutLettering('hey', box(100, 100), hand, page, undefined, 0.6).fontSize).toBe(30);
		const tiny = layoutLettering('what a day', box(20, 20), style, page);
		const scaled = layoutLettering('what a day', box(20, 20), style, page, undefined, 0.6);
		expect(scaled.fontSize).toBe(tiny.fontSize);
	});

	it('splits a word only when that makes the text much larger', () => {
		expect(lines(layoutLettering('because', box(34, 100), style, page))).toEqual(['BE-', 'CAUSE']);
		expect(lines(layoutLettering('because', box(50, 100), style, page))).toEqual(['BECAUSE']);
	});

	it('cuts a word once at most', () => {
		const result = lines(layoutLettering('always complimenting me', box(71, 145), style, page));
		expect(result.filter((line) => line.endsWith('-'))).toHaveLength(1);
		expect(result.join('').replace('-', '')).toBe('ALWAYSCOMPLIMENTINGME');
	});

	it('keeps hyphenated names together when there is room', () => {
		expect(lines(layoutLettering('...Ak-kun', oval(128, 129), style, page))).toEqual(['...AK-KUN']);
		expect(lines(layoutLettering('Hii-chan', box(60, 145), style, page))).toEqual(['HII-', 'CHAN']);
	});

	it('keeps a size set by hand, and all the text, even if it cannot fit', () => {
		const hand = { ...style, autoFit: false, fontSize: 30 };
		const result = layoutLettering('what a day', box(40, 40), hand, page);
		expect(result.fontSize).toBe(30);
		expect(lines(result).join(' ')).toBe('WHAT A DAY');
	});

	it('keeps text on one line in a flat box when it fits comfortably', () => {
		// 12 letters of 0.6em: a name in a box on a character card.
		for (const fontSize of [8, 11, 14, 19]) {
			const hand = { ...style, autoFit: false, fontSize };
			expect(lines(layoutLettering('Ritsu Osanai', box(168, 42), hand, page))).toHaveLength(1);
		}
		expect(lines(layoutLettering('Ritsu Osanai', box(168, 42), style, page))).toHaveLength(1);
		expect(lines(layoutLettering('Ritsu Osanai', box(80, 80), style, page))).toHaveLength(2);
	});

	it('goes back to one line when smaller text makes that possible', () => {
		const flat = box(118, 60);
		expect(lines(layoutLettering('Ritsu Osanai', flat, style, page))).toHaveLength(2);
		const less = layoutLettering('Ritsu Osanai', flat, style, page, undefined, 0.8);
		expect(lines(less)).toEqual(['RITSU OSANAI']);
	});

	it('keeps line breaks typed by hand', () => {
		const result = layoutLettering('so\nit is', box(300, 300), style, page);
		expect(lines(result)).toEqual(['SO', 'IT IS']);
	});

	it('moves the text, not its layout, by the offset', () => {
		const moved = { ...style, offsetX: 7, offsetY: -3 };
		const [a] = layoutLettering('hey', box(100, 100), style, page).pieces;
		const [b] = layoutLettering('hey', box(100, 100), moved, page).pieces;
		expect([b.x - a.x, b.y - a.y]).toEqual([expect.closeTo(7), expect.closeTo(-3)]);
	});

	it('sets vertical text in columns from right to left', () => {
		const vertical = { ...style, writingMode: 'vertical' as const, autoFit: false };
		const { pieces } = layoutLettering('ab\ncd', box(100, 100), vertical, page);
		expect(lines({ pieces })).toEqual(['A', 'B', 'C', 'D']);
		expect(pieces[1].y).toBeGreaterThan(pieces[0].y);
		expect(pieces[1].x).toBeCloseTo(pieces[0].x);
		expect(pieces[2].x).toBeLessThan(pieces[0].x);
		expect(pieces[2].y).toBeCloseTo(pieces[0].y);
	});
});

describe('splitShape', () => {
	// Two joined boxes: a wide one above, a neck at 60, and a narrower one below.
	const joined = [
		[0, 0],
		[100, 0],
		[100, 55],
		[60, 60],
		[90, 65],
		[90, 100],
		[10, 100],
		[10, 65],
		[40, 60],
		[0, 55]
	].map(([x, y]) => ({ x, y }));

	it('cuts joined bubbles where they meet', () => {
		const [top, bottom] = splitShape(joined, 'vertical').map(getBBox);
		expect(top.y + top.height).toBeCloseTo(60, 0);
		expect([bottom.x, bottom.width]).toEqual([10, 80]);
	});

	it('cuts in the middle when no place is narrower', () => {
		const square = [
			{ x: 0, y: 0 },
			{ x: 100, y: 0 },
			{ x: 100, y: 80 },
			{ x: 0, y: 80 }
		];
		const [right, left] = splitShape(square, 'horizontal').map(getBBox);
		expect(left).toEqual({ x: 0, y: 0, width: 50, height: 80 });
		expect(right).toEqual({ x: 50, y: 0, width: 50, height: 80 });
	});

	it('gives the right half first, since manga is read from right to left', () => {
		// Two boxes that touch, the right one a little higher.
		const boxes = [
			[282, 49],
			[429, 54],
			[429, 221],
			[282, 221],
			[276, 270],
			[122, 270],
			[122, 114],
			[279, 110]
		].map(([x, y]) => ({ x, y }));
		const [first, second] = splitShape(boxes, 'horizontal').map(getBBox);
		expect(first.x).toBeGreaterThan(second.x + second.width - 10);
	});

	// A bubble at the top right joined to one at the bottom left, from a real page.
	const diagonal = [
		[347, 79],
		[302, 53],
		[261, 53],
		[207, 103],
		[196, 139],
		[196, 189],
		[143, 184],
		[91, 220],
		[91, 322],
		[122, 353],
		[169, 359],
		[197, 345],
		[230, 309],
		[238, 263],
		[289, 271],
		[347, 242]
	].map(([x, y]) => ({ x, y }));

	it('cuts diagonal bubbles from corner to corner, so that each keeps its whole shape', () => {
		for (const direction of ['vertical', 'horizontal'] as const) {
			const [upper, lower] = splitShape(diagonal, direction);
			expect(getBBox(lower)).toEqual({ x: 91, y: 184, width: 147, height: 175 });
			expect(getBBox(upper)).toEqual({ x: 196, y: 53, width: 151, height: 218 });
		}
	});

	it('does not take the tail of a bubble for another bubble', () => {
		const tailed = [
			[0, 0],
			[200, 0],
			[200, 100],
			[60, 100],
			[50, 130],
			[40, 100],
			[0, 100]
		].map(([x, y]) => ({ x, y }));
		const [right, left] = splitShape(tailed, directionOf(tailed)).map(getBBox);
		expect(left.width).toBeGreaterThan(80);
		expect(right.width).toBeGreaterThan(80);
	});

	it('finds the outline from before a cut, but not for bubbles that only touch', () => {
		const [a, b] = splitShape(diagonal, 'vertical');
		const whole = rejoin(a, b)!;
		expect(whole).toHaveLength(diagonal.length);
		expect(splitShape(whole, 'vertical')).toEqual([a, b]);
		expect(rejoin(a, b.map(({ x, y }) => ({ x: x + 5, y })))).toBeNull();
	});
});

describe('splitInTwo', () => {
	it('cuts between sentences rather than in the middle of one', () => {
		const first = "I feel safer when there's a clear-cut answer.";
		const second = 'If I keep piling them up, my future evaluation will go up too.';
		expect(splitInTwo(`${first} ${second}`)).toEqual([first, second]);
		expect(splitInTwo('What?! "No way!" I am going home now')).toEqual([
			'What?! "No way!"',
			'I am going home now'
		]);
	});

	it('cuts in the middle when there is only one sentence', () => {
		expect(splitInTwo("I'm going to... have a peaceful life!")).toEqual([
			"I'm going to... have",
			'a peaceful life!'
		]);
		expect(splitInTwo('Huh?')).toEqual(['Huh?', '']);
	});

	it('uses line breaks typed by hand', () => {
		expect(splitInTwo('So. Pretty\nright')).toEqual(['So. Pretty', 'right']);
	});
});

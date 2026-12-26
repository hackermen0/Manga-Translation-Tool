import { describe, expect, it } from 'vitest';
import { DEFAULT_TYPESET_STYLE, type MangaBubble, type SfxStyle } from '$lib/stores/EditorTypes';
import { layoutSfx, type Letter } from './layout';
import { paintSfx, type Shape } from './paint';
import { currentFill, matchedTypeset, withFill, withLookOf } from './style';

const STYLE: SfxStyle = {
	fill: 'solid',
	tone: 0,
	dotPitch: 0,
	outline: 0,
	edge: 2,
	stroke: 6,
	roughness: 0,
	tilt: 0,
	vertical: true,
	spine: [
		{ x: 20, y: 0, size: 40 },
		{ x: 20, y: 200, size: 40 }
	]
};
const word = (text: string): Letter[][] =>
	text.split('\n').map((line) => [...line].map((char) => ({ char, ratio: 0.8 })));

describe('layoutSfx', () => {
	it.each(['stacked', 'rotated'] as const)('keeps %s letters in the original area, in order', (arrange) => {
		const placed = layoutSfx(word('GULP'), { ...STYLE, arrange }, 1);
		expect(placed.map((p) => p.char).join('')).toBe('GULP');
		for (const [i, p] of placed.entries()) {
			const [across, down] = arrange === 'stacked' ? [p.width, p.height] : [p.height, p.width];
			expect(p.x - across / 2).toBeGreaterThanOrEqual(-0.01);
			expect(p.x + across / 2).toBeLessThanOrEqual(40.01);
			expect(p.y - down / 2).toBeGreaterThanOrEqual(-0.01);
			expect(p.y + down / 2).toBeLessThanOrEqual(200.01);
			if (i) expect(p.y).toBeGreaterThan(placed[i - 1].y);
		}
	});

	it('makes letters smaller where the original gets smaller, and follows its slant', () => {
		const spine = [
			{ x: 0, y: 0, size: 60 },
			{ x: 80, y: 200, size: 20 }
		];
		const placed = layoutSfx(word('GULP'), { ...STYLE, spine, arrange: 'stacked' }, 1);
		expect(placed[0].height).toBeGreaterThan(1.5 * placed[3].height);
		expect(placed[3].x).toBeGreaterThan(placed[0].x + 40);
	});

	it('leaves short words upright and turns long ones in a narrow space', () => {
		const turned = (text: string) => Math.abs(layoutSfx(word(text), STYLE, 1)[0].angle) > 1;
		expect(turned('GULP')).toBe(false);
		expect(turned('KERRRRPLUNKKK')).toBe(true);
	});

	it('can turn a sideways word every way, at the size it had', () => {
		const spine = [
			{ x: 0, y: 20, size: 40 },
			{ x: 100, y: 50, size: 40 },
			{ x: 200, y: 20, size: 40 }
		];
		const place = (arrange: SfxStyle['arrange']) => {
			const placed = layoutSfx(word('GULP'), { ...STYLE, vertical: false, spine, arrange }, 1);
			const [first, last] = [placed[0], placed[3]];
			const [x, y] = [last.x - first.x, last.y - first.y].map(Math.round);
			return { x, y, turned: Math.abs(first.angle) > 1, size: placed[1].height };
		};
		const [auto, across, turned, stacked] = (
			['auto', 'across', 'rotated', 'stacked'] as const
		).map(place);
		expect([auto.y, across.y, turned.x, stacked.x]).toEqual([0, 0, 0, 0]);
		expect(across.x).toBeGreaterThanOrEqual(auto.x);
		expect([turned.y, stacked.y].every((y) => y > 130)).toBe(true);
		expect([across.turned, turned.turned, stacked.turned]).toEqual([false, true, false]);
		expect(turned.size).toBeCloseTo(across.size);
	});

	it('is the same every time for one sound effect, and scales on request', () => {
		expect(layoutSfx(word('GULP'), STYLE, 7)).toEqual(layoutSfx(word('GULP'), STYLE, 7));
		const height = (scale: number) => layoutSfx(word('GULP'), { ...STYLE, scale }, 7)[0].height;
		expect(height(1.5)).toBeCloseTo(1.5 * height(1));
	});
});

describe('letter spacing', () => {
	it.each(['stacked', 'across', 'rotated'] as const)('spreads %s letters, all the same size', (arrange) => {
		const plain = layoutSfx(word('PHEW'), { ...STYLE, arrange }, 1);
		const wide = layoutSfx(word('PHEW'), { ...STYLE, arrange, spacing: 0.5 }, 1);
		const step = (l: typeof plain) => Math.hypot(l[1].x - l[0].x, l[1].y - l[0].y);
		const tallest = Math.max(...plain.map((p) => p.height));
		expect(step(wide) - step(plain)).toBeGreaterThan(0.45 * tallest);
		expect(wide.map((p) => [p.width, p.height])).toEqual(plain.map((p) => [p.width, p.height]));
		const middle = (l: typeof plain) => (l[0].x + l[3].x + l[0].y + l[3].y) / 4;
		expect(middle(wide)).toBeCloseTo(middle(plain));
	});
});

describe('line breaks', () => {
	const mean = (l: { x: number; y: number }[], k: 'x' | 'y') =>
		l.reduce((sum, p) => sum + p[k], 0) / l.length;
	const split = (arrange: SfxStyle['arrange'], extra: Partial<SfxStyle> = {}) => {
		const placed = layoutSfx(word('GLANCE\nAWAY'), { ...STYLE, arrange, ...extra }, 1);
		expect(placed.map((p) => p.char).join('')).toBe('GLANCEAWAY');
		return [placed.slice(0, 6), placed.slice(6)];
	};

	it('puts the second line below, centred and with letters as large', () => {
		const [top, bottom] = split('across');
		const height = Math.max(...top.map((p) => p.height));
		expect(mean(bottom, 'y') - mean(top, 'y')).toBeGreaterThan(height);
		expect(mean(bottom, 'x')).toBeCloseTo(mean(top, 'x'));
		expect(bottom[0].width).toBeCloseTo(top[0].width);
	});

	it('makes the letters larger than on one line', () => {
		const one = layoutSfx(word('GLANCE AWAY'), { ...STYLE, arrange: 'across' }, 1);
		expect(split('across')[0][0].width).toBeGreaterThan(1.5 * one[0].width);
	});

	it('puts a second stack to the right, inside the original area', () => {
		const [left, right] = split('stacked');
		expect(mean(right, 'x')).toBeGreaterThan(mean(left, 'x') + 10);
		for (const p of [...left, ...right]) {
			expect(p.x - p.width / 2).toBeGreaterThan(-3);
			expect(p.x + p.width / 2).toBeLessThan(43);
		}
	});

	it('bows both lines the same way', () => {
		for (const line of split('across', { curve: 0.5 })) {
			expect(line[0].y).toBeGreaterThan(line[Math.floor(line.length / 2)].y);
		}
	});

	it('ignores empty lines', () => {
		expect(layoutSfx(word('GULP\n'), STYLE, 1)).toEqual(layoutSfx(word('GULP'), STYLE, 1));
	});
});

describe('tilt and curve', () => {
	const level = { ...STYLE, arrange: 'across' as const };
	const middle = (letters: { x: number; y: number }[]) =>
		(['x', 'y'] as const).map((k) => letters.reduce((s, p) => s + p[k], 0) / letters.length);

	it('turns every arrangement around its middle', () => {
		for (const arrange of ['stacked', 'across', 'rotated'] as const) {
			const plain = layoutSfx(word('GULP'), { ...STYLE, arrange }, 1);
			const turned = layoutSfx(word('GULP'), { ...STYLE, arrange, turn: 30 }, 1);
			expect(turned[0].angle - plain[0].angle).toBeCloseTo(Math.PI / 6);
			expect(middle(turned)[0]).toBeCloseTo(middle(plain)[0]);
			expect(middle(turned)[1]).toBeCloseTo(middle(plain)[1]);
		}
	});

	it('turns a word upside down, the same in both directions', () => {
		const plain = layoutSfx(word('GULP'), level, 1);
		const [x, y] = middle(plain);
		for (const turn of [180, -180]) {
			layoutSfx(word('GULP'), { ...level, turn }, 1).forEach((p, i) => {
				expect(p.x).toBeCloseTo(2 * x - plain[i].x);
				expect(p.y).toBeCloseTo(2 * y - plain[i].y);
				expect(Math.cos(p.angle - plain[i].angle)).toBeCloseTo(-1);
			});
		}
	});

	it('bows a level word into an arch, and back the other way', () => {
		const arch = layoutSfx(word('CRASH'), { ...level, curve: 0.5 }, 1);
		expect(arch[0].y).toBeGreaterThan(arch[2].y);
		expect(arch[0].angle).toBeLessThan(arch[4].angle);
		const bowl = layoutSfx(word('CRASH'), { ...level, curve: -0.5 }, 1);
		expect(bowl[0].y).toBeLessThan(bowl[2].y);
	});

	it('leaves a single letter where it is', () => {
		expect(layoutSfx(word('A'), { ...level, curve: 1 }, 1)).toEqual(layoutSfx(word('A'), level, 1));
	});
});

describe('choosing a style', () => {
	const bubble: MangaBubble = { id: 1, points: [], ja_text: '', en_text: '', is_sfx: true };
	const measured = (kind: 'sfx' | 'caption') => ({ id: 1, kind, confident: true, style: STYLE });

	it('gives every fill what it needs to show', () => {
		for (const fill of ['black', 'dots', 'grey', 'white'] as const) {
			const style = { ...STYLE, ...withFill(STYLE, fill) };
			expect(currentFill(style)).toBe(fill);
			if (fill !== 'black') expect(style.outline).toBeGreaterThan(0);
		}
	});

	it('letters sound effects, but captions only when asked, and keeps their place', () => {
		const moved = { ...bubble, typeset: { ...DEFAULT_TYPESET_STYLE, offsetX: 9 } };
		expect(matchedTypeset(moved, measured('sfx'), false)).toMatchObject({ sfx: STYLE, offsetX: 9 });
		expect(matchedTypeset(bubble, measured('caption'), false)).toMatchObject({ sfx: null, outline: true });
		expect(matchedTypeset(bubble, measured('caption'), true).sfx).toEqual(STYLE);
	});

	it('leaves a sentence alone unless it is asked for or lettered already', () => {
		const typeset = { ...DEFAULT_TYPESET_STYLE, fontColor: '#ffffff' };
		const sentence = { ...bubble, en_text: 'What is the right distance to keep?', typeset };
		expect(matchedTypeset(sentence, measured('sfx'), false)).toEqual(typeset);
		expect(matchedTypeset(sentence, measured('sfx'), true).sfx).toEqual(STYLE);
		const lettered = { ...sentence, typeset: { ...typeset, sfx: { ...STYLE, edge: 9 } } };
		expect(matchedTypeset(lettered, measured('sfx'), false).sfx).toEqual(STYLE);
	});

	it('copies the look without the place or shape', () => {
		const own = { ...DEFAULT_TYPESET_STYLE, offsetX: 5, sfx: { ...STYLE, tilt: 9 } };
		const source = { ...DEFAULT_TYPESET_STYLE, fontFamily: 'X', sfx: { ...STYLE, edge: 7, spine: [] } };
		const copied = withLookOf(own, source);
		expect(copied).toMatchObject({ offsetX: 5, fontFamily: 'X', sfx: { edge: 7, tilt: 9 } });
		expect(copied.sfx!.spine).toEqual(STYLE.spine);
	});

	it('leaves other texts where they are when they take the style of a moved one', () => {
		const moved = { ...DEFAULT_TYPESET_STYLE, fontFamily: 'X', fontSize: 30, offsetX: 49, offsetY: 2 };
		const own = { ...DEFAULT_TYPESET_STYLE, offsetX: -5, offsetY: 3 };
		expect(withLookOf(own, moved)).toEqual({ ...moved, offsetX: -5, offsetY: 3 });
		expect(withLookOf(undefined, moved)).toEqual({ ...moved, offsetX: 0, offsetY: 0 });
		expect(withLookOf(moved, moved)).toEqual(moved);
	});
});

/** A 20 px wide bar in the middle of a 60 px square. */
function bar(): Shape {
	const cover = Float32Array.from({ length: 3600 }, (_, i) =>
		i % 60 >= 20 && i % 60 < 40 && i >= 600 && i < 3000 ? 1 : 0
	);
	return { width: 60, height: 60, cover };
}

describe('paintSfx', () => {
	const at = (style: Partial<SfxStyle>) => {
		const pixels = paintSfx(bar(), { ...STYLE, ...style }, 1, 1);
		return (x: number) => [pixels[(30 * 60 + x) * 4], pixels[(30 * 60 + x) * 4 + 3]];
	};

	it('draws solid letters with a white edge of the given width', () => {
		const pixel = at({ edge: 4 });
		expect(pixel(30)).toEqual([0, 255]);
		expect(pixel(42)).toEqual([255, 255]);
		expect(pixel(46)[1]).toBe(0);
	});

	it('keeps hollow letters white inside a dark outline', () => {
		const pixel = at({ fill: 'hollow', tone: 255, outline: 3 });
		expect(pixel(21)[0]).toBe(0);
		expect(pixel(30)[0]).toBe(255);
	});

	it('gives screentone the darkness of the original', () => {
		const pixels = paintSfx(bar(), { ...STYLE, fill: 'tone', tone: 190, dotPitch: 4, outline: 2 }, 1, 1);
		const inner: number[] = [];
		for (let y = 14; y < 46; y++) for (let x = 24; x < 36; x++) inner.push(pixels[(y * 60 + x) * 4]);
		const mean = inner.reduce((sum, v) => sum + v, 0) / inner.length;
		expect(Math.abs(mean - 190)).toBeLessThan(20);
		expect(Math.min(...inner)).toBeLessThan(100);
	});

	it('still shows the fill when the outline is wider than the strokes', () => {
		expect(at({ fill: 'hollow', tone: 255, outline: 15 })(30)[0]).toBe(255);
	});
});

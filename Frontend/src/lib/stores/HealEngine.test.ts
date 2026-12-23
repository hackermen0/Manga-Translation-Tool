import { describe, expect, it } from 'vitest';
import {
	applyHealResult,
	computeAlphaMask,
	extractHighFrequency,
	findAutoSourceOffset,
	gaussianBlur,
	healPatch
} from './HealEngine';

const SIZE = 80;

/** Build an RGBA image from a function returning a grey level per pixel. */
function image(grey: (x: number, y: number) => number): Uint8ClampedArray {
	const data = new Uint8ClampedArray(SIZE * SIZE * 4);
	for (let y = 0; y < SIZE; y++) {
		for (let x = 0; x < SIZE; x++) {
			data.set([grey(x, y), grey(x, y), grey(x, y), 255], (y * SIZE + x) * 4);
		}
	}
	return data;
}

const at = (data: ArrayLike<number>, x: number, y: number) => data[(y * SIZE + x) * 4];
const inSpot = (x: number, y: number) => Math.hypot(x - 40, y - 40) <= 3;

function heal(data: Uint8ClampedArray, radius: number, hardness = 0.75) {
	const { sourceX, sourceY } = findAutoSourceOffset(data, 40, 40, radius, SIZE, SIZE);
	const healed = data.slice();
	const result = healPatch(data, healed, sourceX, sourceY, 40, 40, radius, hardness, SIZE, SIZE);
	applyHealResult(healed, SIZE, result!);
	return healed;
}

describe('gaussianBlur', () => {
	it('leaves a flat image unchanged, including at the borders', () => {
		const blurred = gaussianBlur(
			image(() => 120),
			SIZE,
			SIZE,
			2
		);
		expect(at(blurred, 0, 0)).toBeCloseTo(120, 2);
		expect(at(blurred, 40, 40)).toBeCloseTo(120, 2);
	});
});

describe('extractHighFrequency', () => {
	it('keeps texture and drops flat colour', () => {
		expect(
			at(
				extractHighFrequency(
					image(() => 90),
					SIZE,
					SIZE
				),
				40,
				40
			)
		).toBeCloseTo(0, 2);
		const stripes = extractHighFrequency(
			image((x) => (x % 2 ? 255 : 0)),
			SIZE,
			SIZE
		);
		expect(at(stripes, 41, 40)).toBeGreaterThan(100);
		expect(at(stripes, 40, 40)).toBeLessThan(-100);
	});
});

describe('computeAlphaMask', () => {
	it('is solid inside the hard core and fades to zero at the radius', () => {
		const mask = computeAlphaMask(41, 41, 20, 20, 20, 0.5);
		const row = 20 * 41;
		expect(mask[row + 20]).toBe(1);
		expect(mask[row + 30]).toBe(1);
		expect(mask[row + 35]).toBeCloseTo(0.5);
		expect(mask[row + 40]).toBe(0);
	});

	it('has no fade at full hardness', () => {
		const mask = computeAlphaMask(21, 21, 10, 10, 5, 1);
		expect(new Set(mask)).toEqual(new Set([0, 1]));
	});
});

describe('findAutoSourceOffset', () => {
	it('samples from the cleanest neighbouring area', () => {
		// Noisy everywhere except the area to the left of the brush.
		const data = image((x, y) => (x < 35 ? 200 : (x * 37 + y * 91) % 255));
		expect(findAutoSourceOffset(data, 40, 40, 6, SIZE, SIZE).sourceX).toBeLessThan(40);
	});

	it('never picks a source that falls outside the page', () => {
		const { sourceX, sourceY } = findAutoSourceOffset(
			image(() => 0),
			8,
			8,
			6,
			SIZE,
			SIZE
		);
		expect(sourceX).toBeGreaterThanOrEqual(6);
		expect(sourceY).toBeGreaterThanOrEqual(6);
	});
});

describe('healPatch', () => {
	it('lightens a dark spot towards the surrounding page', () => {
		const page = image((x, y) => (inSpot(x, y) ? 0 : 220));
		const healed = heal(page, 8);
		expect(at(page, 40, 40)).toBe(0);
		expect(at(healed, 40, 40)).toBeGreaterThan(at(page, 40, 40));
	});

	it('does not touch pixels outside the brush', () => {
		const page = image((x, y) => (inSpot(x, y) ? 0 : 100 + x));
		const healed = heal(page, 8);
		for (let y = 0; y < SIZE; y++) {
			for (let x = 0; x < SIZE; x++) {
				if (Math.hypot(x - 40, y - 40) > 8) expect(at(healed, x, y)).toBe(at(page, x, y));
			}
		}
	});

	it('leaves an already clean area alone', () => {
		const page = image(() => 180);
		expect(heal(page, 10)).toEqual(page);
	});
});

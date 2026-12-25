import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRunTranslation } from './EditorApi';
import { money, pageCost, type TranslationModel } from './TranslationSettings';

describe('pageCost', () => {
	const helium = { input_price: 1.5, output_price: 7.5, thinking: 'minimal' } as TranslationModel;

	it('depends on the page image and the half-price setting', () => {
		expect(pageCost(helium, false, false)).toBe('0.10¢');
		expect(pageCost(helium, true, false)).toBe('0.27¢');
		expect(parseFloat(pageCost(helium, true, true))).toBeCloseTo(0.135, 1);
	});

	it('counts the thinking some models cannot skip', () => {
		const thinker = { ...helium, thinking: 'low' };
		expect(parseFloat(pageCost(thinker, true, false))).toBeGreaterThan(0.6);
	});
});

it('shows small amounts in cents', () => {
	expect(money(0.0013)).toBe('0.13¢');
	expect(money(1.2)).toBe('$1.20');
});

describe('apiRunTranslation', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('waits for a slow translation without starting it twice', async () => {
		const replies = [{ status: 'working' }, { status: 'working' }, { status: 'success' }];
		const fetch = vi.fn(async (_url: string, _init?: RequestInit) =>
			Response.json(replies.shift())
		);
		vi.stubGlobal('fetch', fetch);

		expect(await apiRunTranslation('w', 'p', { bubble_id: 3 })).toEqual({ status: 'success' });
		expect(fetch.mock.calls.map(([, init]) => init?.method ?? 'GET')).toEqual([
			'POST',
			'GET',
			'GET'
		]);
		expect(fetch.mock.calls[0][1]?.body).toBe('{"bubble_id":3}');
	});
});

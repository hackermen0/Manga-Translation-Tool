import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

describe('letteringSize', () => {
	const saved = new Map<string, string>();
	beforeEach(() => {
		saved.clear();
		vi.resetModules();
		vi.stubGlobal('localStorage', {
			getItem: (key: string) => saved.get(key) ?? null,
			setItem: (key: string, value: string) => saved.set(key, value)
		});
	});
	afterEach(() => vi.unstubAllGlobals());
	const load = async () => (await import('./LetteringSize.svelte')).letteringSize;

	it('is medium until the user chooses, and then remembers', async () => {
		const size = await load();
		expect([size.name, size.scale]).toEqual(['Medium', 0.85]);
		size.set(100);
		vi.resetModules();
		expect((await load()).name).toBe('Large');
	});

	it('takes an exact amount, within limits', async () => {
		const size = await load();
		size.set(91);
		expect(size.name).toBe('91%');
		size.set(5);
		expect(size.percent).toBe(60);
		size.set(150);
		expect(size.percent).toBe(100);
	});

	it('ignores a saved value that makes no sense', async () => {
		saved.set('letteringSize', 'huge');
		expect((await load()).name).toBe('Medium');
	});
});

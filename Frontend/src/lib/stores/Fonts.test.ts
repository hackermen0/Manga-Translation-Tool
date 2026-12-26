import { beforeEach, describe, expect, it, vi } from 'vitest';
import { KNOWN, INCLUDED, infoOf, knownName } from '$lib/fonts/catalogue';
import type { AddedFont } from './Fonts.svelte';

const KOMIKA: AddedFont = { id: 'a.ttf', family: 'Komika Hand', weight: 400, style: 'normal' };
const BOLD: AddedFont = { ...KOMIKA, id: 'b.ttf', weight: 700 };

let registered: { family: string; weight: string }[];
let answers: Record<string, { status?: number; body: unknown }>;

/** A new store each time, as it lives as long as the page. */
async function open() {
	vi.resetModules();
	const { fonts } = await import('./Fonts.svelte');
	const { DEFAULT_TYPESET_STYLE } = await import('./EditorTypes');
	return { fonts, DEFAULT_TYPESET_STYLE };
}

beforeEach(() => {
	registered = [];
	answers = { GET: { body: { fonts: [] } } };
	vi.stubGlobal(
		'FontFace',
		class {
			weight: string;
			constructor(
				public family: string,
				_source: string,
				{ weight }: { weight: string }
			) {
				this.weight = weight;
			}
		}
	);
	vi.stubGlobal('document', {
		fonts: {
			add: (face: never) => registered.push(face),
			delete: (face: never) => registered.splice(registered.indexOf(face), 1),
			load: async () => []
		}
	});
	vi.stubGlobal('fetch', async (_url: string, init?: RequestInit) => {
		const { status = 200, body } = answers[init?.method ?? 'GET'];
		return new Response(JSON.stringify(body), { status });
	});
	vi.spyOn(console, 'warn').mockImplementation(() => {});
});

describe('names of fonts', () => {
	it('finds the name that chapters use, however the file spells it', () => {
		expect(knownName('Komika Hand')).toBe('Komika Hands');
		expect(knownName('BadaBoom BB')).toBe('Badaboom BB');
		expect(knownName('CreativeBlock BB')).toBe('Creative Block BB');
		expect(knownName('CatholicSchoolGirls BB')).toBe('Catholic School Girls');
		expect(knownName('WhizBang')).toBe('Whiz Bang');
		expect(knownName('augie')).toBe('Augie');
	});

	it('leaves other names alone', () => {
		for (const name of ['CC Spellcaster', '源ノ角ゴシック', 'Komika']) {
			expect(knownName(name)).toBe(name);
			expect(infoOf(name)).toBeUndefined();
		}
	});

	it('lists every font once', () => {
		const names = [...INCLUDED, ...KNOWN].map((f) => f.name);
		expect(new Set(names).size).toBe(names.length);
	});
});

describe("the user's fonts", () => {
	it('come back under the name that chapters use, as one family', async () => {
		answers.GET.body = { fonts: [KOMIKA, BOLD] };
		const { fonts } = await open();
		await Promise.all([fonts.load(), fonts.load()]);
		expect(fonts.families).toEqual(['Komika Hands']);
		expect(registered.map((f) => [f.family, f.weight])).toEqual([
			['Komika Hands', '400'],
			['Komika Hands', '700']
		]);
	});

	it('replace the free defaults once they are added, and again when removed', async () => {
		const { fonts, DEFAULT_TYPESET_STYLE } = await open();
		await fonts.load();
		expect({ ...DEFAULT_TYPESET_STYLE }.fontFamily).toBe('Comic Neue');

		answers.POST = { body: { ...KOMIKA, family: 'CC Wild Words' } };
		expect(await fonts.add(new File([], 'wild.ttf'))).toBe('CC Wild Words');
		expect({ ...DEFAULT_TYPESET_STYLE }.fontFamily).toBe('CC Wild Words');

		answers.DELETE = { body: {} };
		await fonts.remove('CC Wild Words');
		expect({ ...DEFAULT_TYPESET_STYLE }.fontFamily).toBe('Comic Neue');
		expect(registered).toEqual([]);
	});

	it('are not listed twice when added again', async () => {
		answers.POST = { body: KOMIKA };
		const { fonts } = await open();
		await fonts.add(new File([], 'komika.ttf'));
		await fonts.add(new File([], 'komika.ttf'));
		expect(fonts.added).toHaveLength(1);
	});

	it('say why a file was refused', async () => {
		const { fonts } = await open();
		answers.POST = { status: 400, body: { detail: 'This is a zip file.' } };
		await expect(fonts.add(new File([], 'a.zip'))).rejects.toThrow('This is a zip file.');
		answers.POST = { status: 404, body: { detail: 'Not Found' } };
		await expect(fonts.add(new File([], 'a.ttf'))).rejects.toThrow('older version');
		expect(fonts.added).toEqual([]);
	});

	it('are asked for again after the server was away', async () => {
		answers.GET = { status: 500, body: {} };
		const { fonts } = await open();
		await fonts.load();
		expect(fonts.families).toEqual([]);
		answers.GET = { body: { fonts: [KOMIKA] } };
		await fonts.load();
		expect(fonts.families).toEqual(['Komika Hands']);
	});
});

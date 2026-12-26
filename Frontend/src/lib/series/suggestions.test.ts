import { describe, expect, it } from 'vitest';
import { addCharacter, relate, type Character, type Story } from './story';
import { acceptSuggestions, characterKey, decline, listSuggestions } from './suggestions';

const story = (): Story => ({
	honorifics: true,
	notes: '',
	characters: [],
	relationships: [],
	terms: [],
	jokes: [],
	declined: []
});

const person = (id: string, values: Partial<Character>): Character => ({
	...{
		ja: '',
		en: '',
		pronouns: '',
		role: '',
		voice: '',
		looks: '',
		notes: '',
		face: null,
		x: 0,
		y: 0
	},
	...values,
	id
});

const suggested = (): Story => ({
	...story(),
	notes: 'A comedy.',
	characters: [
		person('s1', { ja: '律', en: 'Ritsu', role: 'lead', voice: 'polite' }),
		person('s2', { ja: '津々楽', en: 'Tsuzura', role: 'ex' })
	],
	relationships: [
		{
			id: 'r1',
			a: 's1',
			b: 's2',
			label: 'exes',
			a_calls_b: 'Tsuzura-senpai',
			b_calls_a: 'Ritsu-kun'
		}
	],
	terms: [{ source: '桜木町', target: 'Sakuragicho', note: 'stop' }],
	jokes: [{ source: 'やれやれ', target: '', note: '' }]
});

const keys = (s: Story) => listSuggestions(s, suggested()).map((x) => x.key);

describe('suggestions', () => {
	it('adds everything to an empty series, once', () => {
		const s = story();
		acceptSuggestions(s, suggested(), new Set(keys(s)));
		expect(s.characters.map((c) => c.en)).toEqual(['Ritsu', 'Tsuzura']);
		expect(s.relationships).toHaveLength(1);
		expect([s.terms.length, s.jokes.length, s.notes]).toEqual([1, 1, 'A comedy.']);
		expect(s.declined).toEqual([]);
		expect(keys(s)).toEqual([]);
	});

	it('only offers what is missing, and never replaces what the user wrote', () => {
		const s = story();
		const mine = addCharacter(s, { ja: '律', en: 'Rits', role: 'hero' });
		const other = addCharacter(s, { en: 'tsuzura' });
		Object.assign(relate(s, other.id, mine.id), { label: 'friends', a_calls_b: 'Rits' });
		s.notes = 'Mine.';
		const offered = listSuggestions(s, suggested());
		expect(offered.map((x) => [x.title, x.details, x.isMore])).toEqual([
			['Rits', ['Way of speaking: polite'], true],
			['tsuzura', ['In the original: 津々楽', 'Role: ex'], true],
			['Rits and tsuzura', ['Rits says Tsuzura-senpai'], true],
			['桜木町 = Sakuragicho', ['stop'], false],
			['やれやれ', [], false]
		]);
		acceptSuggestions(s, suggested(), new Set(offered.map((x) => x.key)));
		expect(s.characters[0]).toMatchObject({ en: 'Rits', role: 'hero', voice: 'polite' });
		expect(s.relationships).toHaveLength(1);
		expect(s.relationships[0]).toMatchObject({
			label: 'friends',
			a_calls_b: 'Rits',
			b_calls_a: 'Tsuzura-senpai'
		});
		expect(s.notes).toBe('Mine.');
	});

	it('leaves out what was not chosen, with what depends on it, and does not offer it again', () => {
		const s = story();
		const chosen = new Set(keys(s).filter((key) => key !== characterKey({ ja: '津々楽', en: '' })));
		acceptSuggestions(s, suggested(), chosen);
		expect(s.characters.map((c) => c.en)).toEqual(['Ritsu']);
		expect(s.relationships).toEqual([]);
		expect(keys(s)).toEqual([]);
	});

	it('can connect people without adding to them', () => {
		const s = story();
		addCharacter(s, { ja: '律', en: 'Ritsu' });
		addCharacter(s, { ja: '津々楽', en: 'Tsuzura' });
		acceptSuggestions(s, suggested(), new Set(keys(s).filter((k) => k.startsWith('relationship'))));
		expect(s.characters.map((c) => c.role)).toEqual(['', '']);
		expect(s.relationships[0].label).toBe('exes');
	});

	it('does not bring back what was deleted', () => {
		const s = story();
		decline(s, characterKey({ ja: '律', en: 'Ritsu' }));
		decline(s, characterKey({ ja: '律', en: 'Ritsu' }));
		expect(s.declined).toHaveLength(1);
		expect(listSuggestions(s, suggested()).map((x) => x.title)).not.toContain('Ritsu');
	});
});

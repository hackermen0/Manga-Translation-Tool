import { describe, expect, it } from 'vitest';
import {
	addCharacter,
	addStory,
	changeName,
	freeSpot,
	mergeCharacters,
	relate,
	removeCharacter,
	SPACING,
	type Story
} from './story';

const story = (): Story => ({
	honorifics: true,
	notes: '',
	characters: [],
	relationships: [],
	terms: [],
	jokes: [],
	declined: []
});

describe('changeName', () => {
	it.each([
		['Tsudzura-senpai!', 'Tsudzura', 'Tsuzura', 'Tsuzura-senpai!'],
		["It's Tsudzura's. TSUDZURA!!", 'Tsudzura', 'Tsuzura', "It's Tsuzura's. TSUZURA!!"],
		['May may come. Maybe.', 'May', 'Mei', 'Mei may come. Maybe.'],
		['Rits, not Ritsu', 'Rits', 'Ritz', 'Ritz, not Ritsu'],
		[
			'Kanae Tsudzura? Tsudzura? Kanae!',
			'Kanae Tsudzura',
			'Kanae Tsuzura',
			'Kanae Tsuzura? Tsuzura? Kanae!'
		],
		['Osanai Ritsu, then Ritsu', 'Osanai Ritsu', 'Ritsu Osanai', 'Ritsu Osanai, then Osanai'],
		['Mr. A (B)', 'A (B)', 'C', 'Mr. C'],
		['Éva and Évariste', 'Éva', 'Eva', 'Eva and Évariste']
	])('%s', (text, before, after, expected) => {
		expect(changeName(text, before, after)).toBe(expected);
	});

	it('does nothing without two different names', () => {
		for (const [a, b] of [
			['', 'X'],
			['X', ''],
			['X', ' X ']
		])
			expect(changeName('X', a, b)).toBe('X');
	});
});

describe('the map', () => {
	it('gives every character room', () => {
		const taken: { x: number; y: number }[] = [];
		for (let i = 0; i < 30; i++) taken.push(freeSpot(taken));
		for (const a of taken)
			for (const b of taken)
				if (a !== b) expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThan(SPACING * 0.75);
	});

	it('has one line between two characters', () => {
		const s = story();
		const [a, b] = [addCharacter(s).id, addCharacter(s).id];
		expect(relate(s, b, a)).toBe(relate(s, a, b));
		removeCharacter(s, a);
		expect(s.relationships).toEqual([]);
	});
});

describe('mergeCharacters', () => {
	it('fills in blanks, keeps what is there and moves relationships', () => {
		const s = story();
		const kept = addCharacter(s, { en: 'Ritsu', notes: 'Shy.' });
		const gone = addCharacter(s, {
			en: 'Rits',
			ja: '律',
			notes: 'Tall.',
			face: 'face_00000000.jpg'
		});
		const other = addCharacter(s, { en: 'Tsuzura' });
		relate(s, other.id, kept.id).label = 'exes';
		Object.assign(relate(s, gone.id, other.id), { label: 'friends', a_calls_b: 'Tsuzura-senpai' });
		relate(s, kept.id, gone.id).label = 'the same?';

		mergeCharacters(s, kept.id, gone.id);
		expect(s.characters.map((c) => c.en)).toEqual(['Ritsu', 'Tsuzura']);
		expect(s.characters[0]).toMatchObject({
			ja: '律',
			notes: 'Shy.\nTall.',
			face: 'face_00000000.jpg'
		});
		expect(s.relationships).toHaveLength(1);
		expect(s.relationships[0]).toMatchObject({
			a: other.id,
			label: 'exes',
			b_calls_a: 'Tsuzura-senpai'
		});
	});
});

describe('addStory', () => {
	it('adds what is new and never replaces anything', () => {
		const mine = story();
		const ritsu = addCharacter(mine, { ja: '律', en: 'Ritsu', role: 'lead' });
		mine.terms.push({ source: '先輩', target: 'senpai', note: '' });
		mine.notes = 'Mine.';

		const theirs = story();
		const a = addCharacter(theirs, { ja: '律', en: 'Rits', role: 'hero', voice: 'polite' });
		const b = addCharacter(theirs, { en: 'Tsuzura', x: ritsu.x, y: ritsu.y });
		relate(theirs, a.id, b.id).label = 'exes';
		theirs.terms.push(
			{ source: '先輩', target: 'upperclassman', note: '' },
			{ source: 'x', target: 'y', note: '' }
		);
		theirs.notes = 'Theirs.';
		theirs.honorifics = false;

		addStory(mine, theirs);
		addStory(mine, theirs); // a second time changes nothing
		expect(mine.characters.map((c) => [c.en, c.role, c.voice])).toEqual([
			['Ritsu', 'lead', 'polite'],
			['Tsuzura', '', '']
		]);
		expect(mine.characters[1].x === ritsu.x && mine.characters[1].y === ritsu.y).toBe(false);
		expect(mine.relationships).toHaveLength(1);
		expect(mine.relationships[0]).toMatchObject({ a: ritsu.id, label: 'exes' });
		expect(mine.terms.map((t) => t.target)).toEqual(['senpai', 'y']);
		expect(mine.notes).toBe('Mine.\nTheirs.');
		expect(mine.honorifics).toBe(true);
	});
});

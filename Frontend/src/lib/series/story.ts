/** What a series knows about its story, and the changes that take more than setting a field. */

export interface Character {
	id: string;
	ja: string;
	en: string;
	pronouns: string;
	role: string;
	/** Way of speaking. */
	voice: string;
	looks: string;
	notes: string;
	/** File name of the picture, in the folder of the series. */
	face: string | null;
	/** Place on the map of characters. */
	x: number;
	y: number;
}

export interface Relationship {
	id: string;
	a: string;
	b: string;
	/** How they are related, like "exes". */
	label: string;
	a_calls_b: string;
	b_calls_a: string;
}

/** Also a running joke. */
export interface Term {
	source: string;
	target: string;
	note: string;
}

export interface Story {
	honorifics: boolean;
	notes: string;
	characters: Character[];
	relationships: Relationship[];
	terms: Term[];
	jokes: Term[];
	/** Suggestions that must not come back, by their key; see suggestions.ts. */
	declined: string[];
}

/** Room between the middles of two faces on the map. */
export const SPACING = 270;

const newId = () => crypto.randomUUID().slice(0, 8);

export const nameOf = (character?: Character) => character?.en || character?.ja || 'No name yet';

/** The free place closest to the middle of the map. */
export function freeSpot(taken: { x: number; y: number }[]): { x: number; y: number } {
	for (let ring = 0; ; ring++) {
		const places = ring * 6 || 1;
		for (let i = 0; i < places; i++) {
			const angle = (i / places) * 2 * Math.PI;
			const x = Math.round(ring * SPACING * Math.cos(angle));
			const y = Math.round(ring * SPACING * Math.sin(angle));
			if (taken.every((t) => Math.hypot(t.x - x, t.y - y) >= SPACING * 0.8)) return { x, y };
		}
	}
}

export function addCharacter(story: Story, values: Partial<Character> = {}): Character {
	const character: Character = {
		ja: '',
		en: '',
		pronouns: '',
		role: '',
		voice: '',
		looks: '',
		notes: '',
		face: null,
		...freeSpot(story.characters),
		...values,
		id: newId()
	};
	story.characters.push(character);
	return story.characters[story.characters.length - 1];
}

export function removeCharacter(story: Story, id: string) {
	story.characters = story.characters.filter((c) => c.id !== id);
	story.relationships = story.relationships.filter((r) => r.a !== id && r.b !== id);
}

const between = (story: Story, a: string, b: string) =>
	story.relationships.find((r) => (r.a === a && r.b === b) || (r.a === b && r.b === a));

/** The relationship between two characters, made if there is none. */
export function relate(story: Story, a: string, b: string): Relationship {
	const known = between(story, a, b);
	if (known) return known;
	story.relationships.push({ id: newId(), a, b, label: '', a_calls_b: '', b_calls_a: '' });
	return story.relationships[story.relationships.length - 1];
}

const addNotes = (mine: string, theirs: string) =>
	!theirs || mine.includes(theirs) ? mine : mine ? `${mine}\n${theirs}` : theirs;

/** Fills in what is still empty. Nothing that is there is replaced. */
function complete(mine: Character, theirs: Character) {
	for (const key of ['ja', 'en', 'pronouns', 'role', 'voice', 'looks', 'face'] as const) {
		if (!mine[key]) (mine[key] as string | null) = theirs[key];
	}
	mine.notes = addNotes(mine.notes, theirs.notes);
}

function addRelationship(story: Story, from: Relationship, a: string, b: string) {
	if (a === b) return;
	const mine = relate(story, a, b);
	const isTurned = mine.a !== a;
	mine.label ||= from.label;
	mine.a_calls_b ||= isTurned ? from.b_calls_a : from.a_calls_b;
	mine.b_calls_a ||= isTurned ? from.a_calls_b : from.b_calls_a;
}

/** Two entries turned out to be one person: `gone` goes into `kept`, with its relationships. */
export function mergeCharacters(story: Story, kept: string, gone: string) {
	const into = story.characters.find((c) => c.id === kept);
	const from = story.characters.find((c) => c.id === gone);
	if (!into || !from || into === from) return;
	complete(into, from);
	const moving = story.relationships.filter((r) => r.a === gone || r.b === gone);
	removeCharacter(story, gone);
	for (const r of moving) {
		addRelationship(story, r, r.a === gone ? kept : r.a, r.b === gone ? kept : r.b);
	}
}

const same = (a: string, b: string) =>
	Boolean(a.trim()) && a.trim().toLowerCase() === b.trim().toLowerCase();

/** Adds what another story knows. What is already here is only completed, never replaced. */
export function addStory(story: Story, other: Story) {
	const ids = new Map<string, string>();
	for (const theirs of other.characters) {
		const mine = story.characters.find((c) => same(c.ja, theirs.ja) || same(c.en, theirs.en));
		if (mine) complete(mine, theirs);
		const isFree = story.characters.every(
			(c) => Math.hypot(c.x - theirs.x, c.y - theirs.y) >= SPACING * 0.5
		);
		const place = isFree ? {} : freeSpot(story.characters);
		ids.set(theirs.id, (mine ?? addCharacter(story, { ...theirs, ...place })).id);
	}
	for (const r of other.relationships) {
		addRelationship(story, r, ids.get(r.a)!, ids.get(r.b)!);
	}
	for (const list of ['terms', 'jokes'] as const) {
		for (const theirs of other[list]) {
			const isKnown = story[list].some(
				(t) => same(t.source, theirs.source) || (!theirs.source && same(t.target, theirs.target))
			);
			if (!isKnown) story[list].push({ ...theirs });
		}
	}
	story.notes = addNotes(story.notes, other.notes);
}

const escaped = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/**
 * A text with a name changed, as whole words only. If a full name changes, so do its parts:
 * from "Tsudzura Kanae" to "Tsuzura Kanae" also changes "Tsudzura". Capitals are kept, but
 * "may" is not taken for the name May.
 */
export function changeName(text: string, before: string, after: string): string {
	const [old, now] = [before.trim(), after.trim()];
	if (!old || !now || old === now) return text;
	const names = new Map([[old, now]]);
	const [oldParts, newParts] = [old.split(/\s+/), now.split(/\s+/)];
	if (oldParts.length > 1 && oldParts.length === newParts.length) {
		oldParts.forEach((part, i) => part !== newParts[i] && names.set(part, newParts[i]));
	}
	for (const [from, to] of [...names]) {
		const loud = from.toUpperCase();
		if (from.length > 1 && !names.has(loud)) names.set(loud, to.toUpperCase());
	}
	const longestFirst = [...names.keys()].sort((a, b) => b.length - a.length).map(escaped);
	const pattern = `(?<![\\p{L}\\p{N}])(?:${longestFirst.join('|')})(?![\\p{L}\\p{N}])`;
	return text.replace(new RegExp(pattern, 'gu'), (found) => names.get(found) ?? found);
}

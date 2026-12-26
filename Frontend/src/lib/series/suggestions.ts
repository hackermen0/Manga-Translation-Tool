/** Suggestions from "Fill in from a chapter": what is new in them, and adding what the user wants. */
import { addStory, nameOf, type Character, type Story } from './story';

export interface Suggestion {
	/** The same each time it is suggested, so that a declined one is recognised. */
	key: string;
	kind: 'character' | 'relationship' | 'term' | 'joke' | 'notes';
	title: string;
	details: string[];
	/** Whether it adds to something that is there already. */
	isMore: boolean;
	/** Keys of suggested characters that this one can't do without. */
	needs: string[];
}

const plain = (text: string) => text.trim().toLowerCase();
const same = (a: string, b: string) => Boolean(plain(a)) && plain(a) === plain(b);

type Named = Pick<Character, 'ja' | 'en'>;
const isSame = (a: Named, b: Named) => same(a.ja, b.ja) || same(a.en, b.en);

export const characterKey = (c: Named) => `character ${plain(c.ja) || plain(c.en)}`;
export const termKey = (kind: 'term' | 'joke', source: string) => `${kind} ${plain(source)}`;
export const relationshipKey = (a: Named, b: Named) =>
	`relationship ${[characterKey(a), characterKey(b)].sort().join(' ')}`;

const FIELDS = [
	['ja', 'In the original'],
	['en', 'In English'],
	['pronouns', 'Pronouns'],
	['role', 'Role'],
	['voice', 'Way of speaking'],
	['looks', 'Looks']
] as const;

/** What the series doesn't know yet and the user hasn't declined before. */
export function listSuggestions(story: Story, suggested: Story): Suggestion[] {
	const found: Suggestion[] = [];
	const known = (c: Character) => story.characters.find((mine) => isSame(mine, c));

	for (const c of suggested.characters) {
		const mine = known(c);
		const gaps = FIELDS.filter(([key]) => c[key] && !mine?.[key]);
		if (gaps.length === 0) continue;
		found.push({
			key: characterKey(mine ?? c),
			kind: 'character',
			title: nameOf(mine ?? c),
			details: gaps
				.filter(([key]) => mine || key !== 'en')
				.map(([key, label]) => `${label}: ${c[key]}`),
			isMore: Boolean(mine),
			needs: []
		});
	}

	for (const r of suggested.relationships) {
		const ends = [r.a, r.b].map((id) => suggested.characters.find((c) => c.id === id));
		const [a, b] = ends;
		if (!a || !b) continue;
		const [mineA, mineB] = [known(a), known(b)];
		const mine =
			mineA &&
			mineB &&
			story.relationships.find(
				(m) => [m.a, m.b].includes(mineA.id) && [m.a, m.b].includes(mineB.id)
			);
		const isTurned = mine && mine.a !== mineA?.id;
		const [nameA, nameB] = [nameOf(mineA ?? a), nameOf(mineB ?? b)];
		const details = [
			!mine?.label && r.label,
			!(isTurned ? mine?.b_calls_a : mine?.a_calls_b) &&
				r.a_calls_b &&
				`${nameA} says ${r.a_calls_b}`,
			!(isTurned ? mine?.a_calls_b : mine?.b_calls_a) &&
				r.b_calls_a &&
				`${nameB} says ${r.b_calls_a}`
		].filter((detail): detail is string => Boolean(detail));
		if (details.length === 0) continue;
		found.push({
			key: relationshipKey(mineA ?? a, mineB ?? b),
			kind: 'relationship',
			title: `${nameA} and ${nameB}`,
			details,
			isMore: Boolean(mine),
			needs: [mineA ? null : characterKey(a), mineB ? null : characterKey(b)].filter(
				(key): key is string => key !== null
			)
		});
	}

	for (const [kind, list] of [
		['term', 'terms'],
		['joke', 'jokes']
	] as const) {
		for (const t of suggested[list]) {
			if (story[list].some((mine) => same(mine.source, t.source))) continue;
			found.push({
				key: termKey(kind, t.source),
				kind,
				title: t.target ? `${t.source} = ${t.target}` : t.source,
				details: t.note ? [t.note] : [],
				isMore: false,
				needs: []
			});
		}
	}

	if (suggested.notes && !story.notes.trim()) {
		found.push({
			key: 'notes',
			kind: 'notes',
			title: 'About the story',
			details: [suggested.notes],
			isMore: false,
			needs: []
		});
	}
	return found.filter((s) => !story.declined.includes(s.key));
}

/** Adds the chosen suggestions, and remembers the others so that they don't come back. */
export function acceptSuggestions(story: Story, suggested: Story, chosen: Set<string>) {
	const offered = listSuggestions(story, suggested);
	const wanted = new Set(
		offered
			.filter((s) => chosen.has(s.key) && s.needs.every((key) => chosen.has(key)))
			.map((s) => s.key)
	);
	const known = (c: Character) => story.characters.find((mine) => isSame(mine, c));
	const characters = suggested.characters.flatMap((c) => {
		const mine = known(c);
		if (wanted.has(characterKey(mine ?? c))) return [c];
		// Known already: only there so that a relationship can point to them
		return mine ? [{ ...mine, id: c.id }] : [];
	});
	const byId = new Map(suggested.characters.map((c) => [c.id, known(c) ?? c]));
	const relationships = suggested.relationships.filter((r) => {
		const [a, b] = [byId.get(r.a), byId.get(r.b)];
		return a && b && wanted.has(relationshipKey(a, b));
	});
	const declined = offered.filter((s) => !wanted.has(s.key)).map((s) => s.key);
	addStory(story, {
		...suggested,
		characters,
		relationships,
		terms: suggested.terms.filter((t) => wanted.has(termKey('term', t.source))),
		jokes: suggested.jokes.filter((t) => wanted.has(termKey('joke', t.source))),
		notes: wanted.has('notes') ? suggested.notes : ''
	});
	decline(story, ...declined);
}

/** For what the user doesn't want or deletes: it is not suggested again. */
export function decline(story: Story, ...keys: string[]) {
	for (const key of keys) if (!story.declined.includes(key)) story.declined.push(key);
}

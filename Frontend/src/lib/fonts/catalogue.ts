/** What the app knows about fonts: those that come with it, and popular ones that users add. */

export interface FontInfo {
	name: string;
	/** What the font file calls itself, where that is something else. */
	alias?: string;
	styleType: string;
	purpose: string;
	tone: string;
}

/** These may be passed on freely, so they are in the project. */
export const INCLUDED: FontInfo[] = [
	{
		name: 'Comic Neue',
		styleType: 'Clean Comic Sans',
		purpose: 'Standard Dialogue',
		tone: 'Neutral / Friendly'
	},
	{
		name: 'Patrick Hand',
		styleType: 'Neat Handwriting',
		purpose: 'Internal Thoughts / Quiet SFX',
		tone: 'Soft / Personal'
	},
	{
		name: 'Covered By Your Grace',
		styleType: 'Narrow Marker Handwriting',
		purpose: 'Side Comments / Mumbling',
		tone: 'Casual / Offhand'
	},
	{
		name: 'Bangers',
		styleType: 'Action SFX Display',
		purpose: 'Shouting / Sound Effects',
		tone: 'Excited / High Impact'
	},
	{
		name: 'Luckiest Guy',
		styleType: 'Heavy Rounded Display',
		purpose: 'Outlined Sound Effects',
		tone: 'Loud / Confident'
	},
	{
		name: 'Permanent Marker',
		styleType: 'Rough Marker',
		purpose: 'Angry Shouting / SFX',
		tone: 'Raw / Aggressive'
	}
];

/**
 * These may not be passed on, so users add their own files. The names are the ones that
 * chapters already use.
 */
export const KNOWN: FontInfo[] = [
	{
		name: 'CC Wild Words',
		styleType: 'Comic Serif/Sans Mix',
		purpose: 'Standard Dialogue',
		tone: 'Neutral / Narrative'
	},
	{
		name: 'Manga Temple',
		styleType: 'Classic Manga Sans',
		purpose: 'Standard Dialogue',
		tone: 'Traditional / Narrative'
	},
	{
		name: 'Anime Ace',
		styleType: 'Clean Comic Sans',
		purpose: 'Budget Standard Speech',
		tone: 'Casual / Friendly'
	},
	{
		name: 'Komika Hands',
		alias: 'Komika Hand',
		styleType: 'Clean Dialogue Sans',
		purpose: 'Modern Speech / Thoughts',
		tone: 'Friendly / Energetic'
	},
	{
		name: 'Komika Axis',
		styleType: 'Heavy Rounded Comic',
		purpose: 'Exclamations / Main Dialogue',
		tone: 'Impactful / Confident'
	},
	{
		name: 'Creative Block BB',
		styleType: 'Square Comic Sans',
		purpose: 'Heroic Dialogue / Main Story',
		tone: 'Bold / Energetic'
	},
	{
		name: 'Badaboom BB',
		styleType: 'Action SFX Display',
		purpose: 'Screaming / Sound Effects',
		tone: 'Excited / High Impact'
	},
	{
		name: 'Damn Noisy Kids',
		styleType: 'Jittery SFX',
		purpose: 'Angry Shouting / SFX',
		tone: 'Aggressive / Loud'
	},
	{
		name: 'Feast of Flesh BB',
		styleType: 'Distressed Horror Display',
		purpose: 'Demons / Threatening Speech / SFX',
		tone: 'Scary / Creepy / Menacing'
	},
	{
		name: 'CC Lettering Black',
		styleType: 'Heavy Gothic/Bold',
		purpose: 'Villains / Dark Artifacts',
		tone: 'Menacing / Authoritative'
	},
	{
		name: 'Whiz Bang',
		styleType: 'Jittery / Angular',
		purpose: 'Screaming / Shock',
		tone: 'Panicked / High Energy'
	},
	{
		name: 'Catholic School Girls',
		alias: 'CatholicSchoolGirls BB',
		styleType: 'Chalkboard Handwriting',
		purpose: 'Side Notes / Whispers / Flashbacks',
		tone: 'Cute / Playful'
	},
	{
		name: 'Kid Kosmic',
		styleType: 'Blocky Comic Handwriting',
		purpose: 'Internal Thoughts / Child Characters',
		tone: 'Whimsical / Innocent'
	},
	{
		name: 'Augie',
		styleType: 'Handwriting',
		purpose: 'Internal Monologue',
		tone: 'Intimate / Reflective'
	}
];

const plain = (name: string) => name.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

/** The name used for a font, whatever spelling its file has: "BadaBoom BB" is "Badaboom BB". */
export function knownName(family: string): string {
	const same = (name?: string) => name !== undefined && plain(name) === plain(family);
	const font = [...INCLUDED, ...KNOWN].find(({ name, alias }) => same(name) || same(alias));
	return font?.name ?? family;
}

export function infoOf(name: string): FontInfo | undefined {
	return [...INCLUDED, ...KNOWN].find((font) => font.name === name);
}

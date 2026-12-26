/** The fonts there are to letter with: those of the app, the user's own, and the computer's. */
import { BACKEND_URL } from '$lib/config';
import { INCLUDED, knownName } from '$lib/fonts/catalogue';

/** One font file that the user added. */
export interface AddedFont {
	id: string;
	family: string;
	weight: number;
	style: 'normal' | 'italic';
}

const URL = `${BACKEND_URL}/api/fonts`;

const byName = (a: string, b: string) => a.localeCompare(b);

class Fonts {
	/** Files the user added. Their families have the names that chapters use. */
	added = $state<AddedFont[]>([]);
	/** Families installed on the computer, once the user asked for them. */
	system = $state<string[]>([]);
	/** Whether the server was asked. Until then, nothing can be called missing. */
	asked = $state(false);

	private faces = new Map<string, FontFace>();
	private loading: Promise<void> | null = null;

	/** The families of the added files, each once. */
	get families(): string[] {
		return [...new Set(this.added.map((f) => f.family))].sort(byName);
	}

	/** Gets the user's fonts from the server, the first time. */
	load(): Promise<void> {
		return (this.loading ??= this.fetchAll());
	}

	private async fetchAll() {
		try {
			const response = await fetch(URL);
			if (!response.ok) throw new Error(`Server responded with status ${response.status}`);
			for (const font of (await response.json()).fonts) this.register(font);
		} catch (error) {
			console.warn("The user's fonts could not be loaded:", error);
			this.loading = null; // so that the next page tries again
		}
		this.asked = true;
	}

	private register(font: AddedFont) {
		if (this.faces.has(font.id)) return;
		const family = knownName(font.family);
		const { weight, style } = font;
		// The browser gets the file once something is set in it.
		const face = new FontFace(family, `url("${URL}/${font.id}")`, {
			weight: String(weight),
			style
		});
		document.fonts.add(face);
		this.faces.set(font.id, face);
		// A new list, so that everything that lays text out does it again
		this.added = [...this.added, { ...font, family }];
	}

	/** Adds one font file and returns the name of its family. Errors are meant for the user. */
	async add(file: File): Promise<string> {
		const body = new FormData();
		body.append('file', file);
		let response: Response;
		try {
			response = await fetch(URL, { method: 'POST', body });
		} catch {
			throw new Error("The server isn't running.");
		}
		const answer = await response.json().catch(() => ({}));
		// Only a server from before fonts could be added has nothing at this address.
		if (response.status === 404) throw new Error('The server is an older version. Restart it.');
		if (!response.ok) throw new Error(answer.detail ?? `The server answered ${response.status}.`);
		this.register(answer);
		return knownName(answer.family);
	}

	/** Deletes every file of an added family. */
	async remove(family: string) {
		for (const { id } of this.added.filter((f) => f.family === family)) {
			const response = await fetch(`${URL}/${id}`, { method: 'DELETE' });
			if (!response.ok && response.status !== 404) {
				throw new Error(`Server responded with status ${response.status}`);
			}
			const face = this.faces.get(id);
			if (face) document.fonts.delete(face);
			this.faces.delete(id);
			this.added = this.added.filter((f) => f.id !== id);
		}
	}

	/** Lists what is installed on the computer. Only Chrome and Edge can, with permission. */
	async loadSystem() {
		// @ts-ignore: not in the type definitions yet
		const found: { family: string }[] = await window.queryLocalFonts();
		this.system = [...new Set(found.map((f) => f.family))].sort(byName);
	}

	/** Whether the app has this font itself, or the user added it. */
	has(family: string): boolean {
		return INCLUDED.some((f) => f.name === family) || this.families.includes(family);
	}

	/** Whether text in this font is shown in it, rather than in a replacement. */
	isAvailable(family: string): boolean {
		return this.has(family) || this.system.includes(family) || isInstalled(family);
	}

	/** The first of these that is there. The last one should come with the app. */
	first(...families: string[]): string {
		return families.find((f) => this.has(f)) ?? families[families.length - 1];
	}

	/** Waits until these CSS fonts can be measured: with a replacement, sizes come out wrong. */
	async ready(fonts: Iterable<string>) {
		await this.load();
		await Promise.allSettled([...fonts].map((font) => document.fonts.load(font)));
	}
}

/** Text in a font that isn't there is as wide as in whichever font follows it in the list. */
function isInstalled(family: string): boolean {
	const ctx = document.createElement('canvas').getContext('2d');
	if (!ctx) return true;
	const widthWith = (fallback: string) => {
		ctx.font = `72px "${family}", ${fallback}`;
		return ctx.measureText('mmmiiiWWWlll019').width;
	};
	return widthWith('monospace') === widthWith('serif');
}

export const fonts = new Fonts();

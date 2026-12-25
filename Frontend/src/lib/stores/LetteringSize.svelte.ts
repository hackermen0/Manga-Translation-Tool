/** How much of a bubble automatic lettering fills. A preference of the user, not of a chapter. */

/** In percent of the largest size that fits. */
export const LETTERING_PRESETS = [
	{ name: 'Small', percent: 75 },
	{ name: 'Medium', percent: 85 },
	{ name: 'Large', percent: 100 }
] as const;
export const LEAST_PERCENT = 60;
export const MOST_PERCENT = 100;

const DEFAULT_PERCENT = 85;
const STORAGE_KEY = 'letteringSize';

class LetteringSize {
	percent = $state(DEFAULT_PERCENT);

	constructor() {
		if (typeof localStorage === 'undefined') return;
		const saved = localStorage.getItem(STORAGE_KEY);
		if (saved !== null) this.percent = allowed(Number(saved));
	}

	/** The preset's name, or the exact amount if it is none of them. */
	get name(): string {
		const preset = LETTERING_PRESETS.find(({ percent }) => percent === this.percent);
		return preset?.name ?? `${this.percent}%`;
	}

	get scale(): number {
		return this.percent / 100;
	}

	set(percent: number) {
		this.percent = allowed(percent);
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem(STORAGE_KEY, String(this.percent));
		}
	}
}

function allowed(percent: number): number {
	if (!Number.isFinite(percent)) return DEFAULT_PERCENT;
	return Math.min(MOST_PERCENT, Math.max(LEAST_PERCENT, Math.round(percent)));
}

export const letteringSize = new LetteringSize();

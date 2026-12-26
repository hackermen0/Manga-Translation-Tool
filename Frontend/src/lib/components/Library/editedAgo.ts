const relativeTime = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

const UNITS = [
	['year', 31536000],
	['month', 2592000],
	['day', 86400],
	['hour', 3600],
	['minute', 60]
] as const;

/** Like "Edited 2 hours ago", for a Unix timestamp in seconds. */
export function editedAgo(timestamp: number): string {
	const seconds = timestamp - Date.now() / 1000;
	for (const [unit, size] of UNITS) {
		if (Math.abs(seconds) >= size) {
			return `Edited ${relativeTime.format(Math.round(seconds / size), unit)}`;
		}
	}
	return 'Edited just now';
}

export const count = (amount: number, one: string) => `${amount} ${amount === 1 ? one : `${one}s`}`;

import { BACKEND_URL } from '$lib/config';

const CHECK_MS = 1000;
/** The time left is worked out from the speed over this long. */
const SPEED_WINDOW_MS = 15_000;

interface SetupStatus {
	state: 'ready' | 'downloading' | 'failed' | 'missing';
	/** Why it failed, for the user to read. */
	problem: string;
	/** Sizes in bytes. */
	parts: { label: string; done: number; total: number }[];
}

type Sample = { at: number; done: number };

/** Follows the models the server still has to download, which mostly happens on first use. */
class ModelSetup {
	status = $state<SetupStatus | null>(null);
	/** The user went on to the app while the download continues. */
	inBackground = $state(false);
	private samples = $state<Sample[]>([]);
	private timer: ReturnType<typeof setTimeout> | undefined;

	get done() {
		return this.status?.parts.reduce((sum, part) => sum + part.done, 0) ?? 0;
	}
	get total() {
		return this.status?.parts.reduce((sum, part) => sum + part.total, 0) ?? 0;
	}
	get percent() {
		return this.total ? Math.floor((this.done / this.total) * 100) : 0;
	}
	get secondsLeft() {
		return secondsLeft(this.samples, this.total);
	}
	get isNeeded() {
		return this.status !== null && this.status.state !== 'ready';
	}

	/** Look at what is missing, download it, and keep checking until everything is there. */
	async check(): Promise<void> {
		clearTimeout(this.timer);
		try {
			let status = await request('GET', '');
			if (status?.state === 'missing') status = await request('POST', '/download');
			this.update(status);
		} catch {
			// The server is still starting, or was stopped. Its own screens say so.
		}
		if (this.status?.state !== 'ready' && this.status?.state !== 'failed') {
			this.timer = setTimeout(() => this.check(), CHECK_MS);
		}
	}

	async tryAgain(): Promise<void> {
		this.samples = [];
		try {
			this.update(await request('POST', '/download'));
		} catch {
			return; // The problem stays on screen, with the button to try again.
		}
		await this.check();
	}

	private update(status: SetupStatus | null) {
		this.status = status;
		const now = Date.now();
		const recent = this.samples.filter((sample) => now - sample.at < SPEED_WINDOW_MS);
		this.samples = [...recent, { at: now, done: this.done }];
	}
}

async function request(method: 'GET' | 'POST', path: string): Promise<SetupStatus | null> {
	const response = await fetch(`${BACKEND_URL}/api/models${path}`, { method });
	if (!response.ok) throw new Error(`Server responded with status ${response.status}`);
	return response.json();
}

/** Null until the speed is known. */
export function secondsLeft(samples: Sample[], total: number): number | null {
	const [first, last] = [samples[0], samples[samples.length - 1]];
	if (!first || last.at - first.at < 3000 || last.done <= first.done) return null;
	const bytesPerSecond = ((last.done - first.done) / (last.at - first.at)) * 1000;
	return (total - last.done) / bytesPerSecond;
}

export function timeLeft(seconds: number): string {
	if (seconds < 60) return 'Less than a minute left';
	const minutes = Math.round(seconds / 60);
	if (minutes < 60) return `About ${minutes} ${minutes === 1 ? 'minute' : 'minutes'} left`;
	const hours = Math.round(minutes / 60);
	return `About ${hours} ${hours === 1 ? 'hour' : 'hours'} left`;
}

export const megabytes = (bytes: number) => Math.round(bytes / 1e6);

export const modelSetup = new ModelSetup();

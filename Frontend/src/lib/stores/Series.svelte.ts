import { apiLoadStory, apiSaveStory } from './EditorApi';
import type { Story } from '$lib/series/story';

const SAVE_AFTER_MS = 600;
/** Typing in one field counts as one step to undo, until there is a pause this long. */
const PAUSE_MS = 2000;
const MAX_STEPS = 100;

/** The story of the series that is open in the series manager. Saves itself after each change. */
class SeriesState {
	id = $state<string | null>(null);
	story = $state<Story | null>(null);
	saving = $state<'saved' | 'waiting' | 'failed'>('saved');

	private past = $state.raw<string[]>([]);
	private future = $state.raw<string[]>([]);
	private lastEdit = { what: '', at: 0 };
	private timer: ReturnType<typeof setTimeout> | undefined;
	private running: Promise<void> | null = null;

	canUndo = $derived(this.past.length > 0);
	canRedo = $derived(this.future.length > 0);

	async open(id: string) {
		await this.flush();
		const story = await apiLoadStory(id);
		this.id = id;
		this.story = story;
		this.saving = 'saved';
		this.past = [];
		this.future = [];
	}

	/** Every change goes through here. `what` names it, so that typing can be undone as one. */
	edit<T>(what: string, change: (story: Story) => T): T {
		// Never ignored: the user would believe that it is saved
		if (!this.story) throw new Error('No series is open.');
		const now = Date.now();
		if (what !== this.lastEdit.what || now - this.lastEdit.at > PAUSE_MS) {
			this.past = [...this.past, JSON.stringify(this.story)].slice(-MAX_STEPS);
		}
		this.lastEdit = { what, at: now };
		this.future = [];
		const result = change(this.story);
		this.saveSoon();
		return result;
	}

	undo() {
		this.step('past', 'future');
	}

	redo() {
		this.step('future', 'past');
	}

	private step(from: 'past' | 'future', to: 'past' | 'future') {
		if (!this.story || this[from].length === 0) return;
		this[to] = [...this[to], JSON.stringify(this.story)];
		this.story = JSON.parse(this[from][this[from].length - 1]);
		this[from] = this[from].slice(0, -1);
		this.lastEdit = { what: '', at: 0 };
		this.saveSoon();
	}

	private saveSoon() {
		this.saving = 'waiting';
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.flush(), SAVE_AFTER_MS);
	}

	/** Saves now what still has to be saved. */
	async flush(): Promise<void> {
		clearTimeout(this.timer);
		if (this.running) await this.running;
		if (this.saving === 'saved' || !this.id || !this.story) return;
		this.running = this.save(this.id, $state.snapshot(this.story) as Story);
		await this.running;
		this.running = null;
	}

	private async save(id: string, story: Story) {
		this.saving = 'saved'; // unless something changes meanwhile
		try {
			await apiSaveStory(id, story);
		} catch (err) {
			console.error('Failed to save the series:', err);
			this.saving = 'failed';
		}
	}
}

export const seriesState = new SeriesState();

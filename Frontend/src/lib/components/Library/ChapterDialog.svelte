<script lang="ts">
	import { Button } from '$lib';
	import {
		apiUpdateChapter,
		type ChapterMetadata,
		type SeriesMetadata
	} from '$lib/stores/EditorApi';
	import { focusAll } from './focusAll';

	interface Props {
		chapter: ChapterMetadata;
		series: SeriesMetadata[];
		onclose: () => void;
		/** Gets the series the chapter is in now. */
		onsaved: (seriesId: string) => void;
	}

	let { chapter, series, onclose, onsaved }: Props = $props();

	// The dialog is made anew for each chapter
	// svelte-ignore state_referenced_locally
	let name = $state(chapter.name);
	// svelte-ignore state_referenced_locally
	let seriesId = $state(chapter.series_id);
	let isSaving = $state(false);
	let error = $state('');

	async function save() {
		if (!name.trim() || isSaving) return;
		isSaving = true;
		try {
			const newName = name.trim() === chapter.name ? undefined : name.trim();
			await apiUpdateChapter(chapter.workspace_id, { name: newName, series_id: seriesId });
			onsaved(seriesId);
		} catch (err) {
			console.error('Failed to change the chapter:', err);
			error = 'That could not be saved. Check that the server is running, then try again.';
		} finally {
			isSaving = false;
		}
	}

	const field =
		'focus:ring-primary border-line-strong bg-surface text-ink w-full rounded-xl border px-3 py-2.5 focus:ring-2 focus:outline-none';
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && !isSaving && onclose()} />

<div class="fixed inset-0 z-[100] flex items-center justify-center bg-black/50">
	<div
		role="dialog"
		aria-modal="true"
		aria-labelledby="chapter-title"
		class="border-line-soft bg-surface text-ink w-[90vw] max-w-md rounded-2xl border p-6 shadow-2xl"
	>
		<form
			onsubmit={(e) => {
				e.preventDefault();
				save();
			}}
		>
			<h3 id="chapter-title" class="text-ink mb-4 text-lg font-bold">Rename or move chapter</h3>
			<label class="mb-4 block text-sm">
				<span class="text-strong mb-1 block font-semibold">Name</span>
				<input type="text" bind:value={name} class={field} disabled={isSaving} use:focusAll />
			</label>
			<label class="block text-sm">
				<span class="text-strong mb-1 block font-semibold">Series</span>
				<select bind:value={seriesId} class={field} disabled={isSaving}>
					{#each series as { series_id, name } (series_id)}
						<option value={series_id}>{name}</option>
					{/each}
				</select>
				<span class="text-muted mt-1 block text-xs">
					In another series, it uses the characters and terms of that one.
				</span>
			</label>
			{#if error}
				<p role="alert" class="text-danger mt-2 text-sm">{error}</p>
			{/if}
			<div class="mt-5 flex justify-end gap-3">
				<Button variant="outline" size="sm" type="button" onclick={onclose} disabled={isSaving}>
					Cancel
				</Button>
				<Button size="sm" type="submit" disabled={!name.trim() || isSaving}>Save</Button>
			</div>
		</form>
	</div>
</div>

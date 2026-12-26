<script lang="ts">
	import {
		apiUpdateChapter,
		type ChapterMetadata,
		type SeriesMetadata
	} from '$lib/stores/EditorApi';
	import { field } from './field';
	import { focusAll } from './focusAll';
	import Modal from './Modal.svelte';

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

	async function save() {
		const newName = name.trim() === chapter.name ? undefined : name.trim();
		await apiUpdateChapter(chapter.workspace_id, { name: newName, series_id: seriesId });
		onsaved(seriesId);
	}
</script>

<Modal
	title="Rename or move chapter"
	action="Save"
	isReady={Boolean(name.trim())}
	onaction={save}
	onclose={onclose}
>
	<label class="mb-4 block text-sm">
		<span class="text-strong mb-1 block font-semibold">Name</span>
		<input type="text" bind:value={name} class={field} use:focusAll />
	</label>
	<label class="block text-sm">
		<span class="text-strong mb-1 block font-semibold">Series</span>
		<select bind:value={seriesId} class={field}>
			{#each series as { series_id, name } (series_id)}
				<option value={series_id}>{name}</option>
			{/each}
		</select>
		<span class="text-muted mt-1 block text-xs">
			In another series, it uses the characters and terms of that one.
		</span>
	</label>
</Modal>

<script lang="ts">
	import { editorState } from '$lib/stores/Editor.svelte';
	import { apiDeleteSeries, type SeriesMetadata } from '$lib/stores/EditorApi';
	import { count } from './editedAgo';
	import Modal from './Modal.svelte';

	interface Props {
		series: SeriesMetadata;
		onclose: () => void;
		ondeleted: () => Promise<void>;
	}

	let { series, onclose, ondeleted }: Props = $props();

	let chapters = $derived(series.chapters);
	let pages = $derived(chapters.reduce((sum, c) => sum + c.pages_count, 0));

	async function remove() {
		const ids = chapters.map((c) => c.workspace_id);
		await apiDeleteSeries(series.series_id, ids.length);
		editorState.forgetChapters(ids);
		await ondeleted();
	}
</script>

<Modal
	title={`Delete "${series.name}"?`}
	action={chapters.length ? `Delete ${count(chapters.length, 'chapter')}` : 'Delete series'}
	isDangerous
	onaction={remove}
	onclose={onclose}
>
	{#if chapters.length}
		<p class="text-strong text-sm">
			This also deletes everything in it from Bubblewright: {count(chapters.length, 'chapter')} with
			{count(pages, 'page')}, and all translations, lettering and redrawing on them.
		</p>
		<ul class="text-soft mt-3 max-h-40 list-disc space-y-1 overflow-y-auto pl-5 text-sm">
			{#each chapters as chapter (chapter.workspace_id)}
				<li>{chapter.name} ({count(chapter.pages_count, 'page')})</li>
			{/each}
		</ul>
	{:else}
		<p class="text-strong text-sm">
			It has no chapters. Its characters, terms and notes are deleted.
		</p>
	{/if}
	<p class="text-danger mt-3 text-sm font-semibold">This cannot be undone.</p>
</Modal>

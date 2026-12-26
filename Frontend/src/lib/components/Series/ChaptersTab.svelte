<script lang="ts">
	import { goto } from '$app/navigation';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { editorState } from '$lib';
	import AddPages from '$lib/components/Library/AddPages.svelte';
	import ChapterDialog from '$lib/components/Library/ChapterDialog.svelte';
	import Cover from '$lib/components/Library/Cover.svelte';
	import CoverActions from '$lib/components/Library/CoverActions.svelte';
	import DeleteChapterDialog from '$lib/components/Library/DeleteChapterDialog.svelte';
	import { count, editedAgo } from '$lib/components/Library/editedAgo';
	import {
		apiListSeries,
		apiLoadWorkspace,
		type ChapterMetadata,
		type SeriesMetadata
	} from '$lib/stores/EditorApi';

	interface Props {
		all: SeriesMetadata[];
		series: SeriesMetadata;
		error: string;
		/** Called after a chapter was changed, with the series it is in now. */
		onmoved: (seriesId: string) => Promise<void>;
	}

	let { all = $bindable(), series, error = $bindable(), onmoved }: Props = $props();

	let openingId = $state<string | null>(null);
	let editing = $state<ChapterMetadata | null>(null);
	let deleting = $state<ChapterMetadata | null>(null);

	async function openChapter(workspaceId: string) {
		if (openingId) return;
		openingId = workspaceId;
		error = '';
		try {
			if (editorState.workspaceId !== workspaceId) {
				editorState.initWorkspace(await apiLoadWorkspace(workspaceId));
			}
			await goto('/editor');
		} catch (err) {
			console.error('Failed to open chapter:', err);
			error = 'That chapter could not be opened. Check that the server is running, then try again.';
		} finally {
			openingId = null;
		}
	}

	async function savedChapter(seriesId: string) {
		const changed = editing?.workspace_id;
		editing = null;
		all = await apiListSeries();
		await onmoved(seriesId);
		// The open chapter shows its name and its series
		if (changed && changed === editorState.workspaceId) {
			editorState.initWorkspace(await apiLoadWorkspace(changed));
		}
	}
</script>

<div class="grid grid-cols-[repeat(auto-fill,minmax(160px,190px))] gap-6">
	<AddPages into={series} bind:error={error} />
	{#each series.chapters as chapter (chapter.workspace_id)}
		<CoverActions
			actions={[
				{
					title: `Rename or move ${chapter.name}`,
					icon: Pencil,
					onclick: () => (editing = chapter)
				},
				{ title: `Delete ${chapter.name}`, icon: Trash2, onclick: () => (deleting = chapter) }
			]}
		>
			<Cover
				title={chapter.name}
				image={chapter.cover_url}
				left={editedAgo(chapter.updated_at)}
				right={count(chapter.pages_count, 'page')}
				isOpening={openingId === chapter.workspace_id}
				disabled={openingId !== null}
				onclick={() => openChapter(chapter.workspace_id)}
			/>
		</CoverActions>
	{/each}
</div>

{#if editing}
	<ChapterDialog
		chapter={editing}
		series={all}
		onclose={() => (editing = null)}
		onsaved={savedChapter}
	/>
{:else if deleting}
	<DeleteChapterDialog
		chapter={deleting}
		onclose={() => (deleting = null)}
		ondeleted={async () => {
			all = await apiListSeries();
			deleting = null;
		}}
	/>
{/if}

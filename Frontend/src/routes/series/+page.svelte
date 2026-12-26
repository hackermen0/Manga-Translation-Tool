<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { Button, editorState } from '$lib';
	import AddPages from '$lib/components/Library/AddPages.svelte';
	import ChapterDialog from '$lib/components/Library/ChapterDialog.svelte';
	import Cover from '$lib/components/Library/Cover.svelte';
	import CoverActions from '$lib/components/Library/CoverActions.svelte';
	import DeleteChapterDialog from '$lib/components/Library/DeleteChapterDialog.svelte';
	import DeleteSeriesDialog from '$lib/components/Library/DeleteSeriesDialog.svelte';
	import LibraryScreen from '$lib/components/Library/LibraryScreen.svelte';
	import SeriesDialog from '$lib/components/Library/SeriesDialog.svelte';
	import { count, editedAgo } from '$lib/components/Library/editedAgo';
	import { LANGUAGES } from '$lib/components/Library/languages';
	import {
		apiListSeries,
		apiLoadWorkspace,
		type ChapterMetadata,
		type SeriesMetadata
	} from '$lib/stores/EditorApi';

	let all = $state<SeriesMetadata[] | null>(null);
	let id = $state('');
	let series = $derived(all?.find((s) => s.series_id === id));

	let error = $state('');
	let openingId = $state<string | null>(null);
	let editing = $state<ChapterMetadata | null>(null);
	let deleting = $state<ChapterMetadata | null>(null);
	let isEditing = $state(false);
	let isDeleting = $state(false);

	onMount(() => {
		// Read here, as the page is built before anyone has asked for a series
		id = new URLSearchParams(location.search).get('id') ?? '';
	});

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
		// Its last chapter has moved, and with nothing in it the series is gone
		if (!series) {
			id = seriesId;
			await goto(`/series?id=${id}`, { replaceState: true });
		}
		// The open chapter shows its name and uses the terms of its series
		if (changed && changed === editorState.workspaceId) {
			editorState.initWorkspace(await apiLoadWorkspace(changed));
		}
	}
</script>

<LibraryScreen bind:series={all}>
	<a href="/" class="text-soft hover:text-ink inline-flex items-center gap-1.5 text-sm">
		<ArrowLeft class="h-4 w-4" />
		All series
	</a>
	{#if all && series}
		<div class="mt-3 flex min-h-10 items-center gap-2">
			<h2 class="text-primary min-w-0 truncate text-xl font-semibold">{series.name}</h2>
			<Button
				variant="ghost"
				size="icon"
				class="h-8 w-8 shrink-0"
				title="Edit series"
				icon={Pencil}
				onclick={() => (isEditing = true)}
			/>
			<Button
				variant="ghost"
				size="icon"
				class="h-8 w-8 shrink-0"
				title="Delete series"
				icon={Trash2}
				onclick={() => (isDeleting = true)}
			/>
		</div>
		<p class="text-soft text-sm">
			{LANGUAGES[series.language]}.
			{series.chapters.length === 0
				? 'Add the pages of the first chapter to start.'
				: 'Open a chapter to work on it, or add the next one.'}
		</p>
		{#if error}
			<p role="alert" class="text-danger mt-3 text-sm">{error}</p>
		{/if}
		<div class="mt-6 grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-6">
			<AddPages into={series} bind:error={error} />
			{#each series.chapters as chapter (chapter.workspace_id)}
				<CoverActions
					actions={[
						{
							title: `Rename or move ${chapter.name}`,
							icon: Pencil,
							onclick: () => (editing = chapter)
						},
						{
							title: `Delete ${chapter.name}`,
							icon: Trash2,
							onclick: () => (deleting = chapter)
						}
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
	{:else}
		<p class="text-soft mt-6 text-sm">This series is not here any more.</p>
	{/if}
</LibraryScreen>

{#if editing && all}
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

{#if isEditing && all && series}
	<SeriesDialog
		series={series}
		all={all}
		onclose={() => (isEditing = false)}
		onsaved={async () => {
			all = await apiListSeries();
			isEditing = false;
		}}
	/>
{:else if isDeleting && series}
	<DeleteSeriesDialog
		series={series}
		onclose={() => (isDeleting = false)}
		ondeleted={() => goto('/', { replaceState: true })}
	/>
{/if}

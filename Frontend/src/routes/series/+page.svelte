<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Pencil from '@lucide/svelte/icons/pencil';
	import { Button, editorState } from '$lib';
	import AddPages from '$lib/components/Library/AddPages.svelte';
	import ChapterDialog from '$lib/components/Library/ChapterDialog.svelte';
	import Cover from '$lib/components/Library/Cover.svelte';
	import LibraryScreen from '$lib/components/Library/LibraryScreen.svelte';
	import { count, editedAgo } from '$lib/components/Library/editedAgo';
	import { focusAll } from '$lib/components/Library/focusAll';
	import {
		apiDeleteSeries,
		apiListSeries,
		apiLoadWorkspace,
		apiRenameSeries,
		type ChapterMetadata,
		type SeriesMetadata
	} from '$lib/stores/EditorApi';

	let all = $state<SeriesMetadata[] | null>(null);
	let id = $state('');
	let series = $derived(all?.find((s) => s.series_id === id));

	let error = $state('');
	let openingId = $state<string | null>(null);
	let editing = $state<ChapterMetadata | null>(null);
	let newName = $state<string | null>(null);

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

	/** Changes something on the server, then shows what is there now. */
	async function change(work: () => Promise<void>): Promise<boolean> {
		error = '';
		try {
			await work();
			all = await apiListSeries();
			return true;
		} catch (err) {
			console.error('Failed to change the series:', err);
			error = 'That could not be saved. Check that the server is running, then try again.';
			return false;
		}
	}

	async function saveName() {
		const name = newName?.trim();
		newName = null;
		if (!series || !name || name === series.name) return;
		if (await change(() => apiRenameSeries(id, name))) {
			if (editorState.series?.id === id) editorState.series.name = name;
		}
	}

	async function savedChapter(seriesId: string) {
		const changed = editing?.workspace_id;
		editing = null;
		await change(async () => {});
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
			{#if newName === null}
				<h2 class="text-primary min-w-0 truncate text-xl font-semibold">{series.name}</h2>
				<Button
					variant="ghost"
					size="icon"
					class="h-8 w-8 shrink-0"
					title="Rename series"
					onclick={() => (newName = series?.name ?? '')}
				>
					<Pencil />
				</Button>
			{:else}
				<input
					use:focusAll
					type="text"
					aria-label="Series name"
					bind:value={newName}
					class="focus:ring-primary border-line-strong bg-surface text-ink w-full max-w-lg rounded-md border px-3 py-1.5 text-lg font-semibold focus:ring-2 focus:outline-none"
					onblur={saveName}
					onkeydown={(e) => {
						if (e.key === 'Enter') e.currentTarget.blur();
						if (e.key === 'Escape') newName = null;
					}}
				/>
			{/if}
		</div>
		{#if error}
			<p role="alert" class="text-danger mt-3 text-sm">{error}</p>
		{/if}
		{#if series.chapters.length === 0}
			<p class="text-soft mt-1 text-sm">
				This series has no chapters.
				<button
					class="text-danger underline-offset-4 hover:underline"
					onclick={async () => {
						if (!confirm(`Delete "${series?.name}" with its characters, terms and notes?`)) return;
						if (await change(() => apiDeleteSeries(id))) goto('/');
					}}
				>
					Delete series
				</button>
			</p>
		{/if}

		<div class="mt-6 grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-6">
			<AddPages label="Add chapter" series={all} into={series} bind:error={error} />
			{#each series.chapters as chapter (chapter.workspace_id)}
				<div class="group/chapter relative min-w-0">
					<Cover
						title={chapter.name}
						image={chapter.cover_url}
						left={editedAgo(chapter.updated_at)}
						right={count(chapter.pages_count, 'page')}
						isOpening={openingId === chapter.workspace_id}
						disabled={openingId !== null}
						onclick={() => openChapter(chapter.workspace_id)}
					/>
					<Button
						variant="ghost"
						size="icon"
						class="bg-surface absolute top-2 right-2 h-8 w-8 opacity-0 shadow group-hover/chapter:opacity-100 focus-visible:opacity-100"
						title={`Rename or move ${chapter.name}`}
						onclick={() => (editing = chapter)}
					>
						<Pencil />
					</Button>
				</div>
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
{/if}

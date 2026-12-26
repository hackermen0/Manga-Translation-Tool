<script lang="ts">
	import { goto } from '$app/navigation';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import AddTile from '$lib/components/Library/AddTile.svelte';
	import Cover from '$lib/components/Library/Cover.svelte';
	import CoverActions from '$lib/components/Library/CoverActions.svelte';
	import DeleteSeriesDialog from '$lib/components/Library/DeleteSeriesDialog.svelte';
	import LibraryScreen from '$lib/components/Library/LibraryScreen.svelte';
	import SeriesDialog from '$lib/components/Library/SeriesDialog.svelte';
	import { count, editedAgo } from '$lib/components/Library/editedAgo';
	import { apiListSeries, type SeriesMetadata } from '$lib/stores/EditorApi';

	let series = $state<SeriesMetadata[] | null>(null);
	let isAdding = $state(false);
	let editing = $state<SeriesMetadata | null>(null);
	let deleting = $state<SeriesMetadata | null>(null);

	async function refresh() {
		series = await apiListSeries();
		editing = deleting = null;
	}

	/** Pages go in a series, so a dropped image does nothing here. The browser would open it. */
	function refuseFiles(e: DragEvent) {
		if (!e.dataTransfer?.types.includes('Files')) return;
		e.preventDefault();
		e.dataTransfer.dropEffect = 'none';
	}
</script>

<svelte:window ondragover={refuseFiles} ondrop={refuseFiles} />

<LibraryScreen bind:series={series}>
	{#if series}
		<h2 class="text-primary text-xl font-semibold">Series</h2>
		<p class="text-soft mt-1 text-sm">
			{series.length === 0
				? 'Name your first series, then add the pages of a chapter to it.'
				: 'Open a series to see its chapters or add a new one.'}
		</p>

		<div class="mt-6 grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-6">
			<AddTile
				label="New series"
				hint="Name it, then add its chapters."
				onclick={() => (isAdding = true)}
			/>
			{#each series as one (one.series_id)}
				<CoverActions
					actions={[
						{ title: `Edit ${one.name}`, icon: Pencil, onclick: () => (editing = one) },
						{ title: `Delete ${one.name}`, icon: Trash2, onclick: () => (deleting = one) }
					]}
				>
					<Cover
						title={one.name}
						image={one.chapters[0]?.cover_url ?? null}
						left={editedAgo(one.updated_at)}
						right={count(one.chapters.length, 'chapter')}
						onclick={() => goto(`/series?id=${one.series_id}`)}
					/>
				</CoverActions>
			{/each}
		</div>
	{/if}
</LibraryScreen>

{#if isAdding && series}
	<SeriesDialog
		all={series}
		onclose={() => (isAdding = false)}
		onsaved={(id) => goto(`/series?id=${id}`)}
	/>
{:else if editing && series}
	<SeriesDialog series={editing} all={series} onclose={() => (editing = null)} onsaved={refresh} />
{:else if deleting}
	<DeleteSeriesDialog series={deleting} onclose={() => (deleting = null)} ondeleted={refresh} />
{/if}

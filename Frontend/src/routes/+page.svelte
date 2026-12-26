<script lang="ts">
	import { goto } from '$app/navigation';
	import AddPages from '$lib/components/Library/AddPages.svelte';
	import Cover from '$lib/components/Library/Cover.svelte';
	import LibraryScreen from '$lib/components/Library/LibraryScreen.svelte';
	import { count, editedAgo } from '$lib/components/Library/editedAgo';
	import type { SeriesMetadata } from '$lib/stores/EditorApi';

	let series = $state<SeriesMetadata[] | null>(null);
	let error = $state('');
</script>

<LibraryScreen bind:series={series}>
	{#if series}
		<h2 class="text-primary text-xl font-semibold">Series</h2>
		<p class="text-soft mt-1 text-sm">
			{series.length === 0
				? 'Add the pages of a chapter to start your first series.'
				: 'Open a series to see its chapters, or add pages to start a new chapter.'}
		</p>
		{#if error}
			<p role="alert" class="text-danger mt-3 text-sm">{error}</p>
		{/if}

		<div class="mt-6 grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-6">
			<AddPages label="New chapter" series={series} bind:error={error} />
			{#each series as one (one.series_id)}
				<Cover
					title={one.name}
					image={one.chapters[0]?.cover_url ?? null}
					left={editedAgo(one.updated_at)}
					right={count(one.chapters.length, 'chapter')}
					onclick={() => goto(`/series?id=${one.series_id}`)}
				/>
			{/each}
		</div>
	{/if}
</LibraryScreen>

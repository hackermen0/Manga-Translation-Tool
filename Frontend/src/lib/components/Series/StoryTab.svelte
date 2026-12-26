<script lang="ts">
	import { field } from '$lib/components/Library/field';
	import type { Story } from '$lib/series/story';
	import { apiUpdateChapter, type ChapterMetadata } from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';
	import Field from './Field.svelte';

	let { story, chapters }: { story: Story; chapters: ChapterMetadata[] } = $props();

	let error = $state('');

	/** Summaries belong to the chapter, so that they go with it to another series. */
	async function saveSummary(chapter: ChapterMetadata, summary: string) {
		error = '';
		try {
			await apiUpdateChapter(chapter.workspace_id, { summary });
			chapter.summary = summary;
		} catch (err) {
			console.error('Failed to save the summary:', err);
			error = `The summary of ${chapter.name} was not saved. Check that the server is running, then change it again.`;
		}
	}
</script>

<div class="flex max-w-3xl flex-col gap-8">
	<Field
		label="Notes about the story"
		of={story}
		name="notes"
		rows={6}
		placeholder="Setting, tone and anything else a translator should know. For example: a romantic comedy at a university; they broke up in high school."
	/>

	<label class="flex cursor-pointer items-start gap-3 text-sm">
		<input
			type="checkbox"
			class="accent-primary mt-0.5 h-4 w-4"
			checked={story.honorifics}
			onchange={(e) => {
				const keep = e.currentTarget.checked;
				seriesState.edit('honorifics', (s) => (s.honorifics = keep));
			}}
		/>
		<span>
			<span class="text-strong block font-semibold">Keep Japanese honorifics</span>
			<span class="text-soft">Like Rin-senpai and Kei-kun, instead of leaving them out.</span>
		</span>
	</label>

	<section>
		<h3 class="text-ink font-semibold">What happens in each chapter</h3>
		<p class="text-soft mt-1 text-sm">
			Two or three sentences are enough. They tell the translator what happened before.
		</p>
		{#if error}<p role="alert" class="text-danger mt-2 text-sm">{error}</p>{/if}
		<div class="mt-4 flex flex-col gap-4">
			{#each chapters as chapter (chapter.workspace_id)}
				<label class="block text-sm">
					<span class="text-strong mb-1 block font-semibold">{chapter.name}</span>
					<textarea
						rows="3"
						maxlength="5000"
						class="{field} resize-y text-sm"
						value={chapter.summary}
						onchange={(e) => saveSummary(chapter, e.currentTarget.value)}
					></textarea>
				</label>
			{:else}
				<p class="text-muted text-sm">There are no chapters yet.</p>
			{/each}
		</div>
	</section>
</div>

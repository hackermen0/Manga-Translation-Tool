<script lang="ts">
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { Button, editorState } from '$lib';
	import { field } from '$lib/components/Library/field';
	import { count } from '$lib/components/Library/editedAgo';
	import {
		apiLoadWorkspace,
		apiPreviewTranslation,
		type ChapterMetadata,
		type TranslationPreview
	} from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';

	let { chapters }: { chapters: ChapterMetadata[] } = $props();

	// Starts at the page that is open in the editor
	// svelte-ignore state_referenced_locally
	const open = chapters.find((c) => c.workspace_id === editorState.workspaceId);
	// svelte-ignore state_referenced_locally
	let chapterId = $state((open ?? chapters[0])?.workspace_id);
	let pageIds = $state<string[]>([]);
	let index = $state(0);
	let preview = $state<TranslationPreview | null>(null);
	let error = $state('');

	async function loadChapter(first?: string | null) {
		preview = null;
		error = '';
		try {
			const { pages } = await apiLoadWorkspace(chapterId);
			pageIds = pages.map((p: { page_id: string }) =>
				String(Number(p.page_id.replace('page_', '')))
			);
			index = Math.max(0, pageIds.indexOf(first ?? ''));
			await load();
		} catch (err) {
			fail(err);
		}
	}

	async function load() {
		const [chapter, page] = [chapterId, pageIds[index]];
		if (!page) return;
		error = '';
		try {
			await seriesState.flush();
			const answer = await apiPreviewTranslation(chapter, page);
			// Another page may have been chosen meanwhile
			if (chapter === chapterId && page === pageIds[index]) preview = answer;
		} catch (err) {
			fail(err);
		}
	}

	function fail(err: unknown) {
		console.error('Failed to load the preview:', err);
		preview = null;
		error = 'This page could not be shown. Check that the server is running, then try again.';
	}

	function turn(by: number) {
		index += by;
		load();
	}

	if (open) loadChapter(editorState.activePageId);
	else if (chapters.length) loadChapter();

	const cents = (dollars: number) => `${(dollars * 100).toFixed(2)}¢`;
</script>

<div class="flex max-w-3xl flex-col gap-5">
	<p class="text-soft text-sm">
		This is exactly what is sent when you translate a page. It only gets what that page needs: at
		most eight characters, the terms and jokes that appear on it, your notes, the summaries of this
		chapter and the last one, and the lines just before.
	</p>
	{#if chapters.length === 0}
		<p class="text-muted text-sm">Add a chapter to see what is sent for its pages.</p>
	{:else}
		<div class="flex items-center gap-3">
			<select
				class="{field} w-auto min-w-0 flex-1 text-sm"
				aria-label="Chapter"
				bind:value={chapterId}
				onchange={() => loadChapter()}
			>
				{#each chapters as chapter (chapter.workspace_id)}
					<option value={chapter.workspace_id}>{chapter.name}</option>
				{/each}
			</select>
			<div class="text-soft flex items-center gap-1 text-sm">
				<Button
					variant="ghost"
					size="icon"
					class="h-8 w-8"
					title="Previous page"
					icon={ChevronLeft}
					disabled={index === 0}
					onclick={() => turn(-1)}
				/>
				<span class="w-24 text-center">Page {index + 1} of {pageIds.length}</span>
				<Button
					variant="ghost"
					size="icon"
					class="h-8 w-8"
					title="Next page"
					icon={ChevronRight}
					disabled={index >= pageIds.length - 1}
					onclick={() => turn(1)}
				/>
			</div>
		</div>
		{#if error}
			<p role="alert" class="text-danger text-sm">{error}</p>
		{:else if preview?.request}
			{@const { instructions, text, tokens_in, tokens_out } = preview.request}
			<p class="text-strong text-sm">
				{#if preview.is_finished}
					This page is already translated, so nothing is sent unless you translate it again. That
					would be
				{:else}
					Translating this page sends
				{/if}
				{count(preview.texts, 'text')} to {preview.model}{preview.image
					? ' with a picture of the page'
					: ''}: about {(tokens_in + tokens_out).toLocaleString('en')} tokens{preview.dollars ===
				null
					? ''
					: `, or ${cents(preview.dollars)} on a paid key${preview.half_price ? ' at half price' : ''}`}.
			</p>
			{#each [['Instructions', instructions], ['The page', text]] as [title, sent] (title)}
				<section>
					<h3 class="text-strong mb-1.5 text-sm font-semibold">{title}</h3>
					<pre
						class="border-line bg-surface text-ink max-h-[50vh] overflow-auto rounded-lg border p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap">{sent}</pre>
				</section>
			{/each}
		{:else if preview}
			<p class="text-muted text-sm">
				No Japanese text has been read on this page yet, so there is nothing to send. Open it in the
				editor and read it in the Translation panel first.
			</p>
		{/if}
	{/if}
</div>

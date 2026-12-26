<script lang="ts">
	import { Button } from '$lib';
	import { editorState } from '$lib/stores/Editor.svelte';
	import { apiCreateWorkspace, type SeriesMetadata } from '$lib/stores/EditorApi';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import { nextChapterName } from './chapterName';
	import { count } from './editedAgo';
	import { focusAll } from './focusAll';

	interface Props {
		/** Pages for the new chapter. The dialog is open while this is not empty. */
		files: File[];
		/** All series, to add the chapter to one of them. */
		series: SeriesMetadata[];
		/** The series the chapter goes in, if that is settled. */
		into?: SeriesMetadata;
		/** Called once the chapter exists and is loaded into the editor state. */
		oncreated?: () => void;
	}

	let { files = $bindable(), series, into, oncreated }: Props = $props();

	let seriesName = $state('');
	/** What the user typed, or null to follow the suggestion. */
	let typedName = $state<string | null>(null);
	let isCreating = $state(false);
	let error = $state('');

	let target = $derived(
		into ?? series.find((s) => s.name.trim().toLowerCase() === seriesName.trim().toLowerCase())
	);
	let name = $derived(typedName ?? nextChapterName((target?.chapters ?? []).map((c) => c.name)));
	let isReady = $derived(Boolean(name.trim() && (target || seriesName.trim())));

	function close() {
		files = [];
		seriesName = '';
		typedName = null;
		error = '';
	}

	async function create() {
		if (!isReady || isCreating) return;

		isCreating = true;
		error = '';
		try {
			const where = target ? { series_id: target.series_id } : { series_name: seriesName.trim() };
			editorState.initWorkspace(await apiCreateWorkspace(name.trim(), files, where));
			close();
			oncreated?.();
		} catch (err) {
			console.error('Failed to create chapter:', err);
			error = 'The pages could not be uploaded. Check that the server is running, then try again.';
		} finally {
			isCreating = false;
		}
	}

	const field =
		'focus:ring-primary border-line-strong bg-surface text-ink w-full rounded-xl border px-3 py-2.5 focus:ring-2 focus:outline-none';
</script>

<svelte:window
	onkeydown={(e) => {
		if (e.key === 'Escape' && files.length > 0 && !isCreating) close();
	}}
/>

{#if files.length > 0}
	<div class="fixed inset-0 z-[100] flex items-center justify-center bg-black/50">
		<div
			role="dialog"
			aria-modal="true"
			aria-labelledby="new-chapter-title"
			class="border-line-soft bg-surface text-ink w-[90vw] max-w-md rounded-2xl border p-6 shadow-2xl"
		>
			<form
				onsubmit={(e) => {
					e.preventDefault();
					create();
				}}
			>
				<h3 id="new-chapter-title" class="text-ink mb-2 text-lg font-bold">
					{into ? `Add a chapter to ${into.name}` : 'New chapter'}
				</h3>
				<p class="text-muted mb-4 text-sm">
					With the {count(files.length, 'page')} you selected.
				</p>

				{#if !into}
					<label class="mb-4 block text-sm">
						<span class="text-strong mb-1 block font-semibold">Series</span>
						<input
							use:focusAll
							type="text"
							list="known-series"
							bind:value={seriesName}
							placeholder="Name of the manga"
							class={field}
							disabled={isCreating}
						/>
						<datalist id="known-series">
							{#each series as { series_id, name } (series_id)}
								<option value={name}></option>
							{/each}
						</datalist>
						<span class="text-muted mt-1 block text-xs">
							{#if target}
								Goes with the {count(target.chapters.length, 'chapter')} already in this series.
							{:else}
								Chapters of one series share their characters and terms.
							{/if}
						</span>
					</label>
				{/if}
				<label class="block text-sm">
					<span class="text-strong mb-1 block font-semibold">Chapter</span>
					{#if into}
						<input
							use:focusAll
							type="text"
							bind:value={() => name, (value) => (typedName = value)}
							class={field}
							disabled={isCreating}
						/>
					{:else}
						<input
							type="text"
							bind:value={() => name, (value) => (typedName = value)}
							class={field}
							disabled={isCreating}
						/>
					{/if}
				</label>
				{#if error}
					<p role="alert" class="text-danger mt-2 text-sm">{error}</p>
				{/if}

				<div class="mt-5 flex justify-end gap-3">
					<Button variant="outline" size="sm" type="button" onclick={close} disabled={isCreating}>
						Cancel
					</Button>
					<Button size="sm" type="submit" disabled={!isReady || isCreating}>
						{#if isCreating}
							<Loader2 class="animate-spin" />
							Creating...
						{:else}
							Create
						{/if}
					</Button>
				</div>
			</form>
		</div>
	</div>
{/if}

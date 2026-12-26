<script lang="ts" module>
	import type { Component } from 'svelte';
	import type { IconProps } from '@lucide/svelte';

	interface Props {
		buttonName?: string;
		variant?: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link';
		size?: 'default' | 'sm' | 'lg' | 'icon';
		icon?: Component<IconProps, {}, ''>;
	}
</script>

<script lang="ts">
	import { Button } from '$lib';
	import { editorState } from '$lib/stores/Editor.svelte';
	import {
		apiListSeries,
		apiLoadWorkspace,
		type SeriesMetadata
	} from '$lib/stores/EditorApi';
	import { ACCEPTED_IMAGE_TYPES } from './images';
	import { count } from '$lib/components/Library/editedAgo';
	import NewChapterDialog from '$lib/components/Library/NewChapterDialog.svelte';
	import FolderOpen from '@lucide/svelte/icons/folder-open';
	import LibraryBig from '@lucide/svelte/icons/library-big';
	import Plus from '@lucide/svelte/icons/plus';
	import Loader2 from '@lucide/svelte/icons/loader-2';

	let fileInput = $state<HTMLInputElement | null>(null);
	let { buttonName, variant, size, icon }: Props = $props();

	let dropdownOpen = $state(false);
	let dropdownRef = $state<HTMLDivElement | null>(null);
	let isLoading = $state(false);

	let series = $state<SeriesMetadata[]>([]);

	// Pages picked for a new chapter; the naming dialog shows while there are any
	let selectedFiles = $state<File[]>([]);
	/** A new chapter goes with the one that is open. */
	let into = $derived(series.find((s) => s.series_id === editorState.series?.id));

	async function fetchSeries() {
		isLoading = true;
		try {
			series = await apiListSeries();
		} catch (err) {
			console.error('Failed to fetch the series:', err);
		} finally {
			isLoading = false;
		}
	}

	function toggleDropdown(e: MouseEvent) {
		e.stopPropagation();
		dropdownOpen = !dropdownOpen;
		if (dropdownOpen) {
			fetchSeries();
		}
	}

	function handleWindowClick(e: MouseEvent) {
		if (dropdownOpen && dropdownRef && !dropdownRef.contains(e.target as Node)) {
			dropdownOpen = false;
		}
	}

	async function openChapter(workspaceId: string) {
		dropdownOpen = false;
		if (editorState.workspaceId === workspaceId) return;

		try {
			editorState.initWorkspace(await apiLoadWorkspace(workspaceId));
		} catch (error) {
			console.error('Failed to load chapter:', error);
			alert('That chapter could not be opened. Is the server running?');
		}
	}

	function addPages(e: MouseEvent) {
		e.stopPropagation();
		dropdownOpen = false;
		if (fileInput) {
			fileInput.click();
		}
	}

	function handleFileSelection(event: Event) {
		const target = event.target as HTMLInputElement;
		const files = target.files;

		if (!files || files.length === 0) return;

		selectedFiles = Array.from(files);
		target.value = '';
	}
</script>

<svelte:window onclick={handleWindowClick} />

<input
	bind:this={fileInput}
	type="file"
	id="manga_image"
	accept={ACCEPTED_IMAGE_TYPES.join(', ')}
	multiple
	class="hidden"
	onchange={handleFileSelection}
/>

<div class="relative inline-block text-left" bind:this={dropdownRef}>
	<Button variant={variant} size={size} icon={icon} onclick={toggleDropdown}>
		{buttonName}
	</Button>

	{#if dropdownOpen}
		<div
			class="absolute left-0 z-50 mt-2 flex w-72 origin-top-left flex-col gap-1 overflow-hidden rounded-xl border border-line-soft bg-surface py-2 text-ink shadow-2xl ring-1 ring-black/5 transition-all duration-200"
		>
			<div
				class="flex items-center justify-between border-b border-line-soft px-4 py-2 text-xs font-semibold tracking-wider text-muted uppercase"
			>
				<span>Open a chapter</span>
				{#if isLoading}
					<Loader2 class="h-3 w-3 animate-spin text-faint" />
				{/if}
			</div>

			<div class="max-h-60 overflow-y-auto py-1">
				{#if isLoading && series.length === 0}
					<div class="flex items-center gap-2 px-4 py-3 text-sm text-faint">
						<Loader2 class="text-primary h-4 w-4 animate-spin" />
						<span>Loading...</span>
					</div>
				{:else if series.length === 0}
					<div class="px-4 py-3 text-sm text-faint italic">Nothing saved yet.</div>
				{:else}
					{#each series.filter((s) => s.chapters.length) as { series_id, name, chapters } (series_id)}
						<p class="truncate px-4 pt-2 pb-1 text-xs font-semibold text-soft" title={name}>{name}</p>
						{#each chapters as chapter (chapter.workspace_id)}
							<button
								class="flex w-full items-center justify-between border-l-4 px-4 py-2 text-left text-sm transition-all duration-150 hover:bg-sunken {editorState.workspaceId ===
								chapter.workspace_id
									? 'bg-primary/5 text-primary border-primary font-semibold'
									: 'border-transparent text-strong hover:text-ink'}"
								onclick={() => openChapter(chapter.workspace_id)}
							>
								<span class="truncate pr-2">{chapter.name}</span>
								<span
									class="shrink-0 rounded-full border border-line bg-well px-1.5 py-0.5 text-xs text-faint"
								>
									{count(chapter.pages_count, 'page')}
								</span>
							</button>
						{/each}
					{/each}
				{/if}
			</div>

			<div class="mt-1 border-t border-line-soft pt-1">
				{#if into}
					<button
						class="text-primary flex w-full cursor-pointer items-center gap-2 px-4 py-2.5 text-left text-sm font-semibold transition-all duration-150 hover:bg-sunken"
						onclick={addPages}
						title={`Add a chapter to ${into.name}`}
					>
						<Plus class="text-primary h-4 w-4" />
						New chapter...
					</button>
				{/if}
				<a
					href="/"
					class="text-primary flex w-full items-center gap-2 px-4 py-2.5 text-sm font-semibold transition-all duration-150 hover:bg-sunken"
				>
					<LibraryBig class="text-primary h-4 w-4" />
					All series
				</a>
			</div>
		</div>
	{/if}
</div>

{#if into && selectedFiles.length > 0}
	<NewChapterDialog files={selectedFiles} {into} onclose={() => (selectedFiles = [])} />
{/if}

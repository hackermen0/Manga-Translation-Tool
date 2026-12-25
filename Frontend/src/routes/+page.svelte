<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import ImageOff from '@lucide/svelte/icons/image-off';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Plus from '@lucide/svelte/icons/plus';
	import { editorState } from '$lib';
	import { BACKEND_URL } from '$lib/config';
	import {
		apiListWorkspaces,
		apiLoadWorkspace,
		type WorkspaceMetadata
	} from '$lib/stores/EditorApi';
	import { ACCEPTED_IMAGE_TYPES } from '$lib/components/File/images';
	import NewWorkspaceDialog from '$lib/components/File/NewWorkspaceDialog.svelte';
	import Settings from '$lib/components/Bottombar/Settings/Settings.svelte';

	const RETRY_MS = 2000;
	// The desktop app opens alongside the server, which needs a while to load its models
	const ATTEMPTS_BEFORE_WARNING = 10;

	let workspaces = $state<WorkspaceMetadata[] | null>(null);
	let failedAttempts = $state(0);
	let openingId = $state<string | null>(null);
	let error = $state('');

	let fileInput = $state<HTMLInputElement | null>(null);
	let selectedFiles = $state<File[]>([]);
	let isDraggingFiles = $state(false);

	onMount(() => {
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;

		async function load() {
			try {
				workspaces = await apiListWorkspaces();
			} catch {
				failedAttempts++;
				if (!stopped) timer = setTimeout(load, RETRY_MS);
			}
		}

		load();
		return () => {
			stopped = true;
			clearTimeout(timer);
		};
	});

	async function openWorkspace(id: string) {
		if (openingId) return;
		openingId = id;
		error = '';
		try {
			if (editorState.workspaceId !== id) {
				editorState.initWorkspace(await apiLoadWorkspace(id));
			}
			await goto('/editor');
		} catch (err) {
			console.error('Failed to open workspace:', err);
			error =
				'That workspace could not be opened. Check that the server is running, then try again.';
		} finally {
			openingId = null;
		}
	}

	function selectFiles(files: FileList | null | undefined) {
		const all = Array.from(files ?? []);
		const images = all.filter((file) => ACCEPTED_IMAGE_TYPES.includes(file.type));
		error = all.length > 0 && images.length === 0 ? 'Pages must be PNG, JPG or WebP images.' : '';
		selectedFiles = images;
	}

	function hasFiles(e: DragEvent) {
		return e.dataTransfer?.types.includes('Files') ?? false;
	}

	function handleDragOver(e: DragEvent) {
		if (!hasFiles(e)) return;
		e.preventDefault();
		isDraggingFiles = workspaces !== null && selectedFiles.length === 0;
	}

	function handleDrop(e: DragEvent) {
		if (!hasFiles(e)) return;
		e.preventDefault();
		if (isDraggingFiles) selectFiles(e.dataTransfer?.files);
		isDraggingFiles = false;
	}

	function pageCount(count: number) {
		return `${count} ${count === 1 ? 'page' : 'pages'}`;
	}

	const relativeTime = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

	function editedAgo(timestamp: number) {
		const seconds = timestamp - Date.now() / 1000;
		const units = [
			['year', 31536000],
			['month', 2592000],
			['day', 86400],
			['hour', 3600],
			['minute', 60]
		] as const;
		for (const [unit, size] of units) {
			if (Math.abs(seconds) >= size) {
				return `Edited ${relativeTime.format(Math.round(seconds / size), unit)}`;
			}
		}
		return 'Edited just now';
	}
</script>

<svelte:window
	ondragover={handleDragOver}
	ondragleave={(e) => {
		// relatedTarget is null only when the pointer leaves the window
		if (!e.relatedTarget) isDraggingFiles = false;
	}}
	ondrop={handleDrop}
/>

<input
	bind:this={fileInput}
	type="file"
	accept={ACCEPTED_IMAGE_TYPES.join(', ')}
	multiple
	class="hidden"
	onchange={(e) => {
		selectFiles(e.currentTarget.files);
		e.currentTarget.value = '';
	}}
/>

<div class="bg-secondary flex h-screen w-screen flex-col overflow-hidden border-2">
	<header
		class="border-primary-border bg-background-light flex h-[54px] flex-none items-center border-b-2 px-6"
	>
		<h1 class="text-primary text-base font-semibold">Bubblewright</h1>
	</header>

	<main class="flex-1 overflow-y-auto bg-well shadow-inner">
		{#if workspaces === null}
			<div
				role="status"
				class="flex h-full flex-col items-center justify-center gap-3 px-6 text-center text-sm text-soft"
			>
				<Loader2 class="text-primary h-6 w-6 animate-spin" />
				{#if failedAttempts < ATTEMPTS_BEFORE_WARNING}
					<p>
						{failedAttempts === 0 ? 'Loading workspaces...' : 'Waiting for the server to start...'}
					</p>
				{:else}
					<p class="text-primary font-semibold">No response from the server at {BACKEND_URL}</p>
					<p>Check that the backend is running. This screen will connect as soon as it is.</p>
				{/if}
			</div>
		{:else}
			<div class="mx-auto max-w-6xl px-6 py-8">
				<h2 class="text-primary text-xl font-semibold">Workspaces</h2>
				<p class="mt-1 text-sm text-soft">
					{workspaces.length === 0
						? 'Add the pages of a chapter to create your first workspace.'
						: 'Open a saved chapter, or add pages to start a new one.'}
				</p>
				{#if error}
					<p role="alert" class="mt-3 text-sm text-danger">{error}</p>
				{/if}

				<div class="mt-6 grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-6">
					<button
						class="focus-visible:ring-primary flex aspect-[5/7] cursor-pointer flex-col items-center justify-center gap-2 rounded-md border-2 border-dashed p-4 text-center transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 ring-offset-surface focus-visible:outline-none
						{isDraggingFiles
							? 'border-primary bg-accent/40'
							: 'hover:border-primary hover:bg-accent/20 border-line-heavy bg-surface'}"
						onclick={() => fileInput?.click()}
					>
						<Plus class="text-primary h-7 w-7" />
						<span class="text-primary text-sm font-semibold">
							{isDraggingFiles ? 'Drop to add pages' : 'New workspace'}
						</span>
						<span class="text-xs text-soft">
							Choose pages or drop them here. PNG, JPG or WebP.
						</span>
					</button>

					{#each workspaces as ws (ws.workspace_id)}
						<button
							class="group flex min-w-0 cursor-pointer flex-col rounded-md text-left focus:outline-none"
							onclick={() => openWorkspace(ws.workspace_id)}
							disabled={openingId !== null}
							title={ws.name}
						>
							<span
								class="group-hover:ring-accent group-focus-visible:ring-primary relative flex aspect-[5/7] w-full items-center justify-center overflow-hidden rounded-md bg-surface ring-1 ring-line-strong transition-shadow group-hover:shadow-lg group-hover:ring-4 group-focus-visible:ring-4"
							>
								{#if ws.cover_url}
									<img
										src={`${BACKEND_URL}${ws.cover_url}`}
										alt=""
										loading="lazy"
										class="h-full w-full object-cover object-top"
									/>
								{:else}
									<ImageOff class="h-7 w-7 text-faint" />
								{/if}
								{#if openingId === ws.workspace_id}
									<span class="absolute inset-0 flex items-center justify-center bg-surface/70">
										<Loader2 class="text-primary h-6 w-6 animate-spin" />
									</span>
								{/if}
							</span>
							<span class="text-primary mt-3 w-full truncate text-sm font-semibold">{ws.name}</span>
							<span class="mt-0.5 flex w-full justify-between gap-2 text-xs text-soft">
								<span class="truncate">{editedAgo(ws.updated_at)}</span>
								<span class="shrink-0">{pageCount(ws.pages_count)}</span>
							</span>
						</button>
					{/each}
				</div>
			</div>
		{/if}
	</main>

	<footer
		class="border-primary-border bg-background-light flex h-[4rem] flex-none items-center border-t-2 px-4"
	>
		<Settings />
	</footer>
</div>

<NewWorkspaceDialog bind:files={selectedFiles} oncreated={() => goto('/editor')} />

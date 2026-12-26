<script lang="ts">
	import { onMount } from 'svelte';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { Button, editorState } from '$lib';
	import { BACKEND_URL } from '$lib/config';
	import { field } from '$lib/components/Library/field';
	import Modal from '$lib/components/Library/Modal.svelte';
	import { nameOf, type Character } from '$lib/series/story';
	import { apiCutFace, apiLoadWorkspace, type ChapterMetadata } from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';

	interface Props {
		character: Character;
		chapters: ChapterMetadata[];
		onclose: () => void;
	}

	let { character, chapters, onclose }: Props = $props();

	// svelte-ignore state_referenced_locally
	let chapterId = $state(
		(chapters.find((c) => c.workspace_id === editorState.workspaceId) ?? chapters[0]).workspace_id
	);
	let pages = $state<{ page_id: string; original_url: string }[]>([]);
	let index = $state(0);
	let page = $derived(pages[index]);
	let image = $state<HTMLImageElement | null>(null);
	/** The chosen square, in pixels of the page. */
	let square = $state<{ x: number; y: number; size: number } | null>(null);
	let start: { x: number; y: number } | null = null;

	async function loadChapter() {
		pages = (await apiLoadWorkspace(chapterId)).pages;
		index = 0;
		square = null;
	}

	onMount(loadChapter);

	function turn(by: number) {
		index = Math.max(0, Math.min(pages.length - 1, index + by));
		square = null;
	}

	function onPage(e: PointerEvent) {
		const box = image!.getBoundingClientRect();
		const scale = image!.naturalWidth / box.width;
		return { x: (e.clientX - box.left) * scale, y: (e.clientY - box.top) * scale };
	}

	function draw(e: PointerEvent) {
		if (!start || !image) return;
		const now = onPage(e);
		const [right, down] = [now.x >= start.x, now.y >= start.y];
		const room = Math.min(
			right ? image.naturalWidth - start.x : start.x,
			down ? image.naturalHeight - start.y : start.y
		);
		const size = Math.min(room, Math.max(Math.abs(now.x - start.x), Math.abs(now.y - start.y)));
		square = { x: right ? start.x : start.x - size, y: down ? start.y : start.y - size, size };
	}

	let isLargeEnough = $derived(Boolean(square && square.size >= 16));
	const percent = (part: number, whole = 1) => `${(part / whole) * 100}%`;

	async function save() {
		const face = await apiCutFace(seriesState.id!, {
			workspace_id: chapterId,
			page_id: String(Number(page.page_id.replace('page_', ''))),
			...square!
		});
		seriesState.edit(`face ${face}`, () => (character.face = face));
		onclose();
	}
</script>

<Modal
	title={`Face for ${nameOf(character)}`}
	action="Use this face"
	isReady={isLargeEnough}
	isWide
	onaction={save}
	onclose={onclose}
>
	<div class="flex flex-wrap items-center gap-3">
		<select
			class="{field} w-auto min-w-0 flex-1 text-sm"
			aria-label="Chapter"
			bind:value={chapterId}
			onchange={loadChapter}
		>
			{#each chapters as chapter (chapter.workspace_id)}
				<option value={chapter.workspace_id}>{chapter.name}</option>
			{/each}
		</select>
		<div class="text-soft flex items-center gap-1 text-sm">
			<Button
				variant="ghost"
				size="icon"
				type="button"
				class="h-8 w-8"
				title="Previous page"
				icon={ChevronLeft}
				disabled={index === 0}
				onclick={() => turn(-1)}
			/>
			<span class="w-24 text-center">Page {index + 1} of {pages.length}</span>
			<Button
				variant="ghost"
				size="icon"
				type="button"
				class="h-8 w-8"
				title="Next page"
				icon={ChevronRight}
				disabled={index >= pages.length - 1}
				onclick={() => turn(1)}
			/>
		</div>
	</div>
	<p class="text-muted mt-2 text-sm">Drag a square around the face.</p>
	<div class="bg-well mt-3 flex h-[60vh] items-center justify-center overflow-hidden rounded-lg">
		{#if page}
			<div
				role="presentation"
				class="relative cursor-crosshair touch-none overflow-hidden select-none"
				onpointerdown={(e) => {
					e.currentTarget.setPointerCapture(e.pointerId);
					start = onPage(e);
					square = null;
				}}
				onpointermove={draw}
				onpointerup={() => (start = null)}
				onpointercancel={() => (start = null)}
			>
				<img
					bind:this={image}
					src={`${BACKEND_URL}${page.original_url}`}
					alt={`Page ${index + 1}`}
					draggable="false"
					class="block max-h-[60vh] max-w-full"
				/>
				{#if square && image}
					<div
						class="border-accent pointer-events-none absolute border-2 shadow-[0_0_0_9999px_rgba(0,0,0,0.45)]"
						style:left={percent(square.x, image.naturalWidth)}
						style:top={percent(square.y, image.naturalHeight)}
						style:width={percent(square.size, image.naturalWidth)}
						style:height={percent(square.size, image.naturalHeight)}
					></div>
				{/if}
			</div>
		{/if}
	</div>
</Modal>

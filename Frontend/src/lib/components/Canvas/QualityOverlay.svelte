<script lang="ts">
	import { editorState } from '$lib';
	import { BACKEND_URL } from '$lib/config';
	import RedrawingOverlay from './RedrawingOverlay.svelte';
	import RedrawingCanvasOverlay from './RedrawingCanvasOverlay.svelte';
	import TypesettingOverlay from './TypesettingOverlay.svelte';

	let { intrinsicWidth, intrinsicHeight }: { intrinsicWidth: number; intrinsicHeight: number } =
		$props();

	let overlay: HTMLDivElement | undefined = $state();
	let isDraggingDivider = $state(false);

	function handleSplitDividerPointerDown(e: PointerEvent) {
		e.preventDefault();
		try {
			(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
		} catch (err) {}
		isDraggingDivider = true;
		window.addEventListener('pointermove', handleSplitDividerPointerMove);
		window.addEventListener('pointerup', handleSplitDividerPointerUp);
	}

	function handleSplitDividerPointerMove(e: PointerEvent) {
		if (!isDraggingDivider || !overlay) return;
		const rect = overlay.getBoundingClientRect();
		const relativeX = e.clientX - rect.left;
		const percentage = Math.max(0, Math.min(100, (relativeX / rect.width) * 100));
		editorState.qcSplitPercentage = percentage;
	}

	function handleSplitDividerPointerUp(e: PointerEvent) {
		if (isDraggingDivider) {
			try {
				(e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
			} catch (err) {}
			isDraggingDivider = false;
			window.removeEventListener('pointermove', handleSplitDividerPointerMove);
			window.removeEventListener('pointerup', handleSplitDividerPointerUp);
		}
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	bind:this={overlay}
	class="pointer-events-none absolute top-0 left-0 h-full w-full overflow-hidden select-none"
	style="
		opacity: {editorState.qcMode === 'onion' ? editorState.qcBlendValue / 100 : 1};
		clip-path: {editorState.qcMode === 'split'
		? `polygon(${editorState.qcSplitPercentage}% 0, 100% 0, 100% 100%, ${editorState.qcSplitPercentage}% 100%)`
		: 'none'};
	"
>
	{#if editorState.activePage?.inpaintedUrl}
		<img
			src={`${BACKEND_URL}${editorState.activePage.inpaintedUrl}`}
			alt="Inpainted Background"
			draggable="false"
			class="pointer-events-none absolute top-1/2 left-1/2 max-h-full max-w-full object-contain"
			style="
				transform: translate(-50%, -50%);
				width: auto;
				height: auto;
			"
		/>
	{:else}
		<!-- Fallback to original image if not inpainted yet -->
		<img
			src={`${BACKEND_URL}${editorState.activePage?.originalUrl}`}
			alt="Original Background"
			draggable="false"
			class="pointer-events-none absolute top-1/2 left-1/2 max-h-full max-w-full object-contain"
			style="
				transform: translate(-50%, -50%);
				width: auto;
				height: auto;
			"
		/>
	{/if}

	<RedrawingOverlay intrinsicWidth={intrinsicWidth} intrinsicHeight={intrinsicHeight} />

	<RedrawingCanvasOverlay intrinsicWidth={intrinsicWidth} intrinsicHeight={intrinsicHeight} />

	<TypesettingOverlay
		intrinsicWidth={intrinsicWidth}
		intrinsicHeight={intrinsicHeight}
		interactive={false}
	/>
</div>

<!-- Split slider line divider handle -->
{#if editorState.qcMode === 'split'}
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="bg-accent pointer-events-auto absolute top-0 bottom-0 z-50 flex w-1 cursor-ew-resize items-center justify-center"
		style="left: {editorState.qcSplitPercentage}%; transform: translateX(-50%);"
		onpointerdown={handleSplitDividerPointerDown}
	>
		<div
			class="bg-accent pointer-events-none flex h-8 w-8 items-center justify-center rounded-full border-2 border-white text-white shadow-lg transition-transform select-none hover:scale-110 active:scale-95"
		>
			<svg
				xmlns="http://www.w3.org/2000/svg"
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="3"
				stroke-linecap="round"
				stroke-linejoin="round"
				class="lucide lucide-chevrons-left-right"
				><path d="m9 7-5 5 5 5"></path><path d="m15 7 5 5-5 5"></path></svg
			>
		</div>
	</div>
{/if}

<!-- Inpainting Mask Highlight (neon pulsing overlay) -->
{#if editorState.qcHighlightInpaint && editorState.activePage?.bubbles}
	<svg
		viewBox="0 0 {intrinsicWidth} {intrinsicHeight}"
		class="pointer-events-none absolute top-0 left-0 z-45 h-full w-full"
	>
		{#each editorState.activePage.bubbles as bubble (bubble.id)}
			{@const pointsString = bubble.points.map((p) => `${p.x},${p.y}`).join(' ')}
			<polygon
				points={pointsString}
				fill="rgba(255, 0, 92, 0.4)"
				stroke="rgba(255, 0, 92, 0.9)"
				stroke-width={intrinsicWidth * 0.0025}
				class="animate-pulse"
			></polygon>
		{/each}
	</svg>
{/if}

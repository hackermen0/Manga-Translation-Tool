<script lang="ts">
	import { BACKEND_URL } from '$lib/config';
	import { editorState, historyManager } from '$lib';

	let { intrinsicWidth, intrinsicHeight } = $props<{
		intrinsicWidth: number;
		intrinsicHeight: number;
	}>();

	let svgElement: SVGSVGElement;
	let isDrawing = $state(false);
	let currentStrokePoints = $state<{ x: number; y: number }[]>([]);
	let pendingSnapshot: any = null;

	let cursorX = $state(0);
	let cursorY = $state(0);
	let showCursor = $state(false);


	let originalImageUrl = $derived.by(() => {
		if (!editorState.activePage) return '';
		return `${BACKEND_URL}${editorState.activePage.originalUrl}`;
	});

	let isDrawingTool = $derived(
		editorState.activeRedrawingTool === 'eraser' || editorState.activeRedrawingTool === 'restore'
	);
	let isActive = $derived(editorState.activeSession === 'redrawing' && isDrawingTool);

	function getIntrinsicCoordinates(clientX: number, clientY: number) {
		const ctm = svgElement.getScreenCTM();
		if (!ctm) {
			const rect = svgElement.getBoundingClientRect();
			const rawX = clientX - rect.left;
			const rawY = clientY - rect.top;
			const scaleX = intrinsicWidth / rect.width;
			const scaleY = intrinsicHeight / rect.height;
			return { x: rawX * scaleX, y: rawY * scaleY };
		}
		const inverseCTM = ctm.inverse();
		const pt = new DOMPoint(clientX, clientY);
		const svgPt = pt.matrixTransform(inverseCTM);
		return { x: svgPt.x, y: svgPt.y };
	}

	function handlePointerDown(e: PointerEvent) {
		if (editorState.activeSession !== 'redrawing' || !isDrawingTool) return;
		if (e.target instanceof Element) e.target.setPointerCapture(e.pointerId);

		pendingSnapshot = historyManager.captureSnapshot(editorState.activePageId!);

		isDrawing = true;
		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		currentStrokePoints = [coords];
	}

	function handlePointerMove(e: PointerEvent) {
		if (editorState.activeSession === 'redrawing' && isDrawingTool) {
			showCursor = true;
			const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
			cursorX = coords.x;
			cursorY = coords.y;
		}

		if (!isDrawing) return;
		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		currentStrokePoints = [...currentStrokePoints, coords];
	}

	function handlePointerUp(e: PointerEvent) {
		if (!isDrawing) return;
		if (e.target instanceof Element && e.target.hasPointerCapture(e.pointerId)) {
			e.target.releasePointerCapture(e.pointerId);
		}

		isDrawing = false;
		if (currentStrokePoints.length > 0 && editorState.activePage) {
			editorState.activePage.redrawingStrokes.push({
				points: currentStrokePoints,
				brushSize: editorState.brushSize,
				brushColor: editorState.brushColor,
				type: editorState.activeRedrawingTool as 'eraser' | 'restore'
			});
			if (pendingSnapshot) {
				historyManager.recordSnapshotChange(editorState.activePageId!, pendingSnapshot);
				pendingSnapshot = null;
			}
			editorState.saveRedrawingStrokes();
		}
		currentStrokePoints = [];
	}

	function handlePointerEnter() {
		if (editorState.activeSession === 'redrawing' && isDrawingTool) {
			showCursor = true;
		}
	}

	function handlePointerLeave() {
		showCursor = false;
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<svg
	bind:this={svgElement}
	viewBox="0 0 {intrinsicWidth} {intrinsicHeight}"
	class="absolute top-0 left-0 h-full w-full {isActive ? 'pointer-events-auto' : 'pointer-events-none'}"
	style="cursor: none; z-index: {isActive ? 45 : 40};"
	onpointerdown={handlePointerDown}
	onpointermove={handlePointerMove}
	onpointerup={handlePointerUp}
	onpointerenter={handlePointerEnter}
	onpointerleave={handlePointerLeave}
>
	<!-- Only the stroke being drawn; finished ones are painted by RedrawingCanvasOverlay. -->
	{#if isDrawing && currentStrokePoints.length > 0}
		{@const points = currentStrokePoints.map((p) => `${p.x},${p.y}`).join(' ')}
		{@const restoring = editorState.activeRedrawingTool === 'restore'}
		{#snippet line(color: string)}
			<polyline
				{points}
				fill="none"
				stroke={color}
				stroke-width={editorState.brushSize}
				stroke-linecap="round"
				stroke-linejoin="round"
			></polyline>
		{/snippet}
		{#if restoring}
			<mask id="restore-mask" maskUnits="userSpaceOnUse">
				{@render line('white')}
			</mask>
			<image
				href={originalImageUrl}
				x="0"
				y="0"
				width={intrinsicWidth}
				height={intrinsicHeight}
				mask="url(#restore-mask)"
				preserveAspectRatio="none"
			></image>
		{:else}
			{@render line(editorState.brushColor)}
		{/if}
	{/if}

	{#if showCursor && editorState.activeSession === 'redrawing' && isDrawingTool}
		<circle
			cx={cursorX}
			cy={cursorY}
			r={editorState.brushSize / 2}
			fill="none"
			stroke={editorState.activeRedrawingTool === 'restore' ? '#3b82f6' : '#333333'}
			stroke-width={Math.max(1, intrinsicWidth * 0.001)}
			stroke-dasharray="{Math.max(2, intrinsicWidth * 0.003)} {Math.max(2, intrinsicWidth * 0.003)}"
			style="pointer-events: none;"
		></circle>
		<circle
			cx={cursorX}
			cy={cursorY}
			r={Math.max(1, intrinsicWidth * 0.0015)}
			fill={editorState.activeRedrawingTool === 'restore' ? '#3b82f6' : '#333333'}
			style="pointer-events: none;"
		></circle>
	{/if}
</svg>

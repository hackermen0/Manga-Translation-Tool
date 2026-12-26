<script lang="ts">
	import { editorState, historyManager } from '$lib';
	import { DEFAULT_TYPESET_STYLE } from '$lib/stores/Editor.svelte';
	import { layoutBubble } from '$lib/export/bubbleLayout';
	import { letteringSize } from '$lib/stores/LetteringSize.svelte';
	import { fontOf, KERNING } from '$lib/export/textLayout';
	import { renderSfx } from '$lib/sfx/renderSfx';
	import type { MangaBubble } from '$lib/stores/Editor.svelte';
	let { intrinsicWidth, intrinsicHeight, interactive = true } = $props<{
		intrinsicWidth: number;
		intrinsicHeight: number;
		interactive?: boolean;
	}>();
	let svgElement: SVGSVGElement;
	let pendingSnapshot: any = null;

	// Bumped once fonts finish loading: text measured with a fallback font is the wrong size.
	let fontsVersion = $state(0);
	$effect(() => {
		const families = new Set(
			(editorState.activePage?.bubbles ?? []).map(
				(b) => (b.typeset ?? DEFAULT_TYPESET_STYLE).fontFamily
			)
		);
		Promise.allSettled([...families].map((f) => document.fonts.load(`16px "${f}"`))).then(
			() => fontsVersion++
		);
	});

	function layOut(bubble: MangaBubble) {
		fontsVersion;
		const page = { width: intrinsicWidth, height: intrinsicHeight };
		return layoutBubble(bubble, editorState.activePage!.bubbles, page, letteringSize.scale);
	}

	function drawSfx(bubble: MangaBubble) {
		fontsVersion;
		const sfx = renderSfx(bubble);
		return sfx && { ...sfx, url: sfx.canvas.toDataURL() };
	}

	// Dragging state
	let dragBubbleId: number | null = $state(null);
	let dragStartX = 0;
	let dragStartY = 0;
	let dragStartOffsetX = 0;
	let dragStartOffsetY = 0;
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
	function handleTextPointerDown(e: PointerEvent, bubbleId: number) {
		if (handleBubbleAction(e, bubbleId)) return;

		if (editorState.activeTypesettingTool !== 'drag') return;

		const bubble = editorState.activePage?.bubbles.find((b) => b.id === bubbleId);
		if (!bubble) return;

		pendingSnapshot = historyManager.captureSnapshot(editorState.activePageId!);

		if (!bubble.typeset) {
			bubble.typeset = { ...DEFAULT_TYPESET_STYLE };
		}

		dragBubbleId = bubbleId;
		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		dragStartX = coords.x;
		dragStartY = coords.y;
		dragStartOffsetX = bubble.typeset.offsetX ?? 0;
		dragStartOffsetY = bubble.typeset.offsetY ?? 0;
		window.addEventListener('pointermove', handleDragMove);
		window.addEventListener('pointerup', handleDragUp);
	}
	function handleDragMove(e: PointerEvent) {
		if (dragBubbleId === null || !editorState.activePage) return;
		e.preventDefault();
		const bubble = editorState.activePage.bubbles.find((b) => b.id === dragBubbleId);
		if (!bubble || !bubble.typeset) return;
		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		bubble.typeset.offsetX = dragStartOffsetX + (coords.x - dragStartX);
		bubble.typeset.offsetY = dragStartOffsetY + (coords.y - dragStartY);
	}
	function handleDragUp() {
		dragBubbleId = null;
		window.removeEventListener('pointermove', handleDragMove);
		window.removeEventListener('pointerup', handleDragUp);
		if (pendingSnapshot) {
			historyManager.recordSnapshotChange(editorState.activePageId!, pendingSnapshot);
			pendingSnapshot = null;
		}
		editorState.saveTypesetting();
	}
	let hoveredBubbleId = $state<number | null>(null);
	let activeVertexBubbleId = $state<number | null>(null);
	let activePointIndex = $state<number | null>(null);
	let vertexDragStartX = 0;
	let vertexDragStartY = 0;

	function handleBubbleAction(e: PointerEvent, bubbleId: number) {
		e.stopPropagation();
		e.preventDefault();
		editorState.activeBubbleId = bubbleId;

		if (editorState.activeTypesettingTool === 'delete') {
			historyManager.recordState(editorState.activePageId!);
			editorState.activePage!.bubbles = editorState.activePage!.bubbles.filter(
				(b) => b.id !== bubbleId
			);
			if (editorState.activeBubbleId === bubbleId) {
				editorState.activeBubbleId = editorState.activePage!.bubbles[0]?.id ?? null;
			}
			editorState.saveBubbles();
			editorState.saveTypesetting();
			return true;
		}

		return false;
	}

	function handleBubbleClick(e: PointerEvent, bubbleId: number) {
		handleBubbleAction(e, bubbleId);
	}
	let isDrawing = $state(false);
	let drawStartX = $state(0);
	let drawStartY = $state(0);
	let drawCurrentX = $state(0);
	let drawCurrentY = $state(0);

	function handleBubbleDblClick(e: MouseEvent, bubbleId: number) {
		e.stopPropagation();
		e.preventDefault();
		editorState.activeBubbleId = bubbleId;
	}

	/** Adds a point where the outline of the selected bubble was double-clicked. */
	function addPointAt(e: MouseEvent) {
		const bubble = editorState.activePage?.bubbles.find((b) => b.id === editorState.activeBubbleId);
		if (!bubble) return;
		const pixel = intrinsicWidth / svgElement.getBoundingClientRect().width;
		editorState.addPoint(bubble, getIntrinsicCoordinates(e.clientX, e.clientY), 10 * pixel);
	}

	function handleVertexPointerDown(e: PointerEvent, bubbleId: number, pointIndex: number) {
		if (editorState.activeTypesettingTool !== 'edit') return;
		e.stopPropagation();
		e.preventDefault();

		pendingSnapshot = historyManager.captureSnapshot(editorState.activePageId!);

		editorState.activeBubbleId = bubbleId;

		activeVertexBubbleId = bubbleId;
		activePointIndex = pointIndex;

		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		vertexDragStartX = coords.x;
		vertexDragStartY = coords.y;

		window.addEventListener('pointermove', handleVertexPointerMove);
		window.addEventListener('pointerup', handleVertexPointerUp);
	}

	function handleVertexPointerMove(e: PointerEvent) {
		if (activeVertexBubbleId === null || activePointIndex === null || !editorState.activePage) return;
		e.preventDefault();

		const bubble = editorState.activePage.bubbles.find((b) => b.id === activeVertexBubbleId);
		if (!bubble) return;

		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		bubble.points[activePointIndex].x = coords.x;
		bubble.points[activePointIndex].y = coords.y;
	}

	function handleVertexPointerUp(e: PointerEvent) {
		if (activeVertexBubbleId === null) return;

		activeVertexBubbleId = null;
		activePointIndex = null;

		window.removeEventListener('pointermove', handleVertexPointerMove);
		window.removeEventListener('pointerup', handleVertexPointerUp);

		if (pendingSnapshot) {
			historyManager.recordSnapshotChange(editorState.activePageId!, pendingSnapshot);
			pendingSnapshot = null;
		}

		editorState.saveBubbles();
		editorState.saveTypesetting();
	}

	function handleSvgPointerDown(e: PointerEvent) {
		if (!interactive || editorState.activeTypesettingTool !== 'text' || !editorState.activePage) return;
		e.preventDefault();

		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		isDrawing = true;
		drawStartX = coords.x;
		drawStartY = coords.y;
		drawCurrentX = coords.x;
		drawCurrentY = coords.y;

		window.addEventListener('pointermove', handleSvgPointerMove);
		window.addEventListener('pointerup', handleSvgPointerUp);
	}

	function handleSvgPointerMove(e: PointerEvent) {
		if (!isDrawing) return;
		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		drawCurrentX = coords.x;
		drawCurrentY = coords.y;
	}

	function handleSvgPointerUp(e: PointerEvent) {
		if (!isDrawing) return;
		isDrawing = false;
		window.removeEventListener('pointermove', handleSvgPointerMove);
		window.removeEventListener('pointerup', handleSvgPointerUp);

		if (!editorState.activePage) return;

		let x1 = Math.min(drawStartX, drawCurrentX);
		let y1 = Math.min(drawStartY, drawCurrentY);
		let x2 = Math.max(drawStartX, drawCurrentX);
		let y2 = Math.max(drawStartY, drawCurrentY);
		let w = x2 - x1;
		let h = y2 - y1;

		// If click instead of drag, use default size
		if (w < 10 && h < 10) {
			w = 150;
			h = 80;
			x1 = Math.max(0, Math.min(drawStartX - w / 2, intrinsicWidth - w));
			y1 = Math.max(0, Math.min(drawStartY - h / 2, intrinsicHeight - h));
			x2 = x1 + w;
			y2 = y1 + h;
		}

		const points = [
			{ x: x1, y: y1 },
			{ x: x2, y: y1 },
			{ x: x2, y: y2 },
			{ x: x1, y: y2 }
		];

		historyManager.recordState(editorState.activePageId!);
		const page = editorState.activePage;
		const newId = Math.max(...page.bubbles.map((b) => b.id), 0) + 1;

		const newBubble: MangaBubble = {
			id: newId,
			points,
			ja_text: '',
			en_text: '',
			is_sfx: false,
			typeset: { ...DEFAULT_TYPESET_STYLE }
		};

		page.bubbles.push(newBubble);
		editorState.activeBubbleId = newId;

		// Switch tool back to select so they can interact with the new bubble
		editorState.setTypesettingTool('select');
		editorState.saveBubbles();
		editorState.saveTypesetting();
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<svg
	bind:this={svgElement}
	data-typesetting-overlay-interactive={interactive}
	viewBox="0 0 {intrinsicWidth} {intrinsicHeight}"
	class="typesetting-overlay-svg {interactive ? 'pointer-events-auto' : 'pointer-events-none'} absolute top-0 left-0 z-50 h-full w-full"
	style={interactive && editorState.activeTypesettingTool === 'text' ? 'cursor: crosshair;' : ''}
	onpointerdown={handleSvgPointerDown}
	ondblclickcapture={(e) => {
		if (interactive && editorState.activeTypesettingTool === 'edit') addPointAt(e);
	}}
>
	{#if isDrawing}
		{@const px = Math.min(drawStartX, drawCurrentX)}
		{@const py = Math.min(drawStartY, drawCurrentY)}
		{@const pw = Math.abs(drawCurrentX - drawStartX)}
		{@const ph = Math.abs(drawCurrentY - drawStartY)}
		<rect
			x={px}
			y={py}
			width={pw}
			height={ph}
			fill="rgba(99, 102, 241, 0.1)"
			stroke="#6366f1"
			stroke-width={intrinsicWidth * 0.002}
			stroke-dasharray={`${intrinsicWidth * 0.005}`}
			rx="4"
		></rect>
	{/if}

	{#if editorState.activePage?.bubbles}
		{#each editorState.activePage.bubbles as bubble (bubble.id)}
			{@const style = bubble.typeset ?? DEFAULT_TYPESET_STYLE}
			{@const isSelected = editorState.activeBubbleId === bubble.id}
			{@const pointsString = bubble.points.map((p) => `${p.x},${p.y}`).join(' ')}
			<g>
				<!-- Bubble boundary outline -->
				<polygon
					points={pointsString}
					fill={interactive && editorState.activeTypesettingTool === 'delete' && hoveredBubbleId === bubble.id
						? 'rgba(239, 68, 68, 0.15)'
						: (isSelected && interactive ? 'rgba(99, 102, 241, 0.08)' : 'transparent')}
					stroke={interactive && editorState.activeTypesettingTool === 'delete' && hoveredBubbleId === bubble.id
						? '#ef4444'
						: (isSelected && interactive ? '#6366f1' : 'rgba(156, 163, 175, 0.4)')}
					stroke-width={intrinsicWidth * (isSelected && interactive ? 0.002 : 0.0012)}
					stroke-dasharray={isSelected && interactive ? 'none' : `${intrinsicWidth * 0.005}`}
					class="{interactive ? (editorState.activeTypesettingTool === 'delete' ? 'cursor-pointer hover:fill-red-200/30' : (editorState.activeTypesettingTool === 'edit' ? 'cursor-default' : 'cursor-pointer')) : ''} transition-colors duration-150"
					onpointerdown={interactive ? (e) => handleBubbleClick(e, bubble.id) : null}
					ondblclick={interactive ? (e) => handleBubbleDblClick(e, bubble.id) : null}
					onpointerenter={() => {
						if (interactive) hoveredBubbleId = bubble.id;
					}}
					onpointerleave={() => {
						if (interactive) hoveredBubbleId = null;
					}}
				></polygon>
				<!-- Text rendered inside the bubble via foreignObject -->
				{#if bubble.en_text?.trim() && style.sfx}
					{@const sfx = drawSfx(bubble)}
					{#if sfx}
						<image
							href={sfx.url}
							x={sfx.x + (style.offsetX ?? 0)}
							y={sfx.y + (style.offsetY ?? 0)}
							width={sfx.width}
							height={sfx.height}
							style="cursor: {interactive && editorState.activeTypesettingTool === 'drag' ? 'move' : 'pointer'};"
							class={interactive ? 'pointer-events-auto' : 'pointer-events-none'}
							onpointerdown={interactive ? (e) => handleTextPointerDown(e, bubble.id) : null}
							ondblclick={interactive ? (e) => handleBubbleDblClick(e, bubble.id) : null}
							onpointerenter={() => {
								if (interactive) hoveredBubbleId = bubble.id;
							}}
							onpointerleave={() => {
								if (interactive) hoveredBubbleId = null;
							}}
						></image>
					{/if}
				{:else if bubble.en_text?.trim()}
					{@const { fontSize, pieces, box } = layOut(bubble)}
					{@const dragging = interactive && editorState.activeTypesettingTool === 'drag'}
					{@const lettering = `font: ${fontOf(style, fontSize)}; font-kerning: ${KERNING}; letter-spacing: ${style.letterSpacing ?? 0}px;`}
					<g
						style="cursor: {dragging ? 'move' : interactive && editorState.activeTypesettingTool === 'edit' ? 'default' : 'pointer'};"
						class="{interactive ? 'pointer-events-auto' : 'pointer-events-none'} select-none"
						onpointerdown={interactive ? (e) => handleTextPointerDown(e, bubble.id) : null}
						ondblclick={interactive ? (e) => handleBubbleDblClick(e, bubble.id) : null}
						onpointerenter={() => {
							if (interactive) hoveredBubbleId = bubble.id;
						}}
						onpointerleave={() => {
							if (interactive) hoveredBubbleId = null;
						}}
					>
						<rect
							{...box}
							fill={isSelected && dragging ? 'rgba(99, 102, 241, 0.04)' : 'transparent'}
							stroke={dragging ? (isSelected ? '#6366f1' : 'rgba(156, 163, 175, 0.5)') : 'none'}
							stroke-dasharray="3"
							rx="4"
						></rect>
						<!-- Every border before any letter, so none covers a neighbouring line. -->
						{#if style.outline}
							{#each pieces as { text, x, y }}
								<text
									{x}
									{y}
									style={lettering}
									fill="none"
									stroke={style.outlineColor ?? '#ffffff'}
									stroke-width={style.outlineWidth ?? 2}
									stroke-linejoin="round"
									stroke-linecap="round">{text}</text
								>
							{/each}
						{/if}
						{#each pieces as { text, x, y }}
							<text {x} {y} style={lettering} fill={style.fontColor}>{text}</text>
						{/each}
					</g>
				{/if}

				<!-- Polygon edit handles -->
				{#if interactive && editorState.activeTypesettingTool === 'edit' && isSelected}
					{#each bubble.points as point, i}
						<circle
							cx={point.x}
							cy={point.y}
							r={intrinsicWidth * 0.004}
							fill="white"
							stroke="#6366f1"
							stroke-width="2"
							class="cursor-crosshair transition-transform hover:scale-150"
							style="transform-origin: {point.x}px {point.y}px;"
							onpointerdown={(e) => handleVertexPointerDown(e, bubble.id, i)}
							oncontextmenu={() => {
								if (activePointIndex === null) editorState.deletePoint(bubble, i);
							}}
						></circle>
					{/each}
				{/if}
			</g>
		{/each}
	{/if}
</svg>

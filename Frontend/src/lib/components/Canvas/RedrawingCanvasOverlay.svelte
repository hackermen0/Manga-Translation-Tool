<script lang="ts">
	import { BACKEND_URL } from '$lib/config';
	import { editorState, historyManager } from '$lib';
	import { cloneAt, createStrokeCanvas, drawStrokes, healAt, type StrokeSources } from '$lib/export/strokes';

	let { intrinsicWidth, intrinsicHeight } = $props<{
		intrinsicWidth: number;
		intrinsicHeight: number;
	}>();


	let containerDiv: HTMLDivElement;
	let displayCanvas = $state<HTMLCanvasElement | undefined>(undefined);
	let cursorCanvas = $state<HTMLCanvasElement | undefined>(undefined);

	/** A page as it was before any strokes. */
	interface LoadedPage extends StrokeSources {
		cleanCanvas: HTMLCanvasElement;
	}
	let loadedPage = $state.raw<LoadedPage | null>(null);
	let isReady = $derived(loadedPage !== null);

	// The page with its strokes, and which of them it already has.
	let editOverlayCanvas: HTMLCanvasElement | null = null;
	let drawnStrokes: string[] = [];
	let cloneSourceCanvas: HTMLCanvasElement | null = null;
	let activeOverlayImageData: ImageData | null = null;

	let pendingSnapshot: any = null;

	let isDrawing = $state(false);
	let cursorX = $state(0);
	let cursorY = $state(0);
	let showCursor = $state(false);
	let strokePoints: { x: number; y: number }[] = [];

	let cloneDeltaX = 0;
	let cloneDeltaY = 0;

	let showSourceIndicator = $state(false);
	let sourceIndicatorX = $state(0);
	let sourceIndicatorY = $state(0);

	let isSessionActive = $derived(
		editorState.activeSession === 'redrawing' ||
			editorState.activeSession === 'typesetting' ||
			editorState.activeSession === 'quality'
	);
	let isActive = $derived(
		editorState.activeSession === 'redrawing' &&
			(editorState.activeRedrawingTool === 'heal' || editorState.activeRedrawingTool === 'clone')
	);

	let imageUrls = $derived.by(() => {
		const page = editorState.activePage;
		if (!page || !isSessionActive) return null;
		// As one string, so that only a real change loads the images again.
		return JSON.stringify([page.pageId, page.originalUrl, page.inpaintedUrl ?? page.originalUrl]);
	});

	$effect(() => {
		loadedPage = null;
		if (!imageUrls) return;
		let current = true; // another page may be opened before the images arrive
		const [, original, clean] = JSON.parse(imageUrls) as string[];
		Promise.all([loadImage(original), loadImage(clean)])
			.then(([originalImage, cleanImage]) => {
				if (!current) return;
				const { naturalWidth: width, naturalHeight: height } = cleanImage;
				const cleanCtx = drawImage(cleanImage, width, height);
				editOverlayCanvas = drawImage(cleanImage, width, height).canvas;
				drawnStrokes = [];
				loadedPage = {
					original: drawImage(originalImage, width, height).canvas,
					clean: cleanCtx.getImageData(0, 0, width, height).data,
					cleanCanvas: cleanCtx.canvas
				};
			})
			.catch((err) => console.error('Failed to load the page for redrawing:', err));
		return () => (current = false);
	});

	function loadImage(url: string): Promise<HTMLImageElement> {
		return new Promise((resolve, reject) => {
			const img = new Image();
			img.crossOrigin = 'anonymous';
			img.onload = () => resolve(img);
			img.onerror = () => reject(new Error(`Could not load ${url}`));
			img.src = `${BACKEND_URL}${url}`;
		});
	}

	function drawImage(img: HTMLImageElement, width: number, height: number) {
		const ctx = createStrokeCanvas(width, height);
		ctx.drawImage(img, 0, 0, width, height);
		return ctx;
	}

	function renderDisplay() {
		if (!displayCanvas || !editOverlayCanvas) return;
		const ctx = displayCanvas.getContext('2d')!;
		ctx.clearRect(0, 0, intrinsicWidth, intrinsicHeight);
		ctx.drawImage(editOverlayCanvas, 0, 0);
	}

	$effect(() => {
		// Resizing a canvas empties it, so a new size means painting it again.
		void [intrinsicWidth, intrinsicHeight];
		const strokes = editorState.activePage?.redrawingStrokes ?? [];
		if (!displayCanvas) return;
		if (!loadedPage || strokes.length === 0) {
			// Nothing to add: the page underneath shows, with its own opacity.
			displayCanvas.getContext('2d')!.clearRect(0, 0, intrinsicWidth, intrinsicHeight);
		}
		if (!loadedPage || !editOverlayCanvas) return;

		const wanted = strokes.map((s) => JSON.stringify(s));
		const ctx = editOverlayCanvas.getContext('2d')!;
		// New strokes go on top of what is there; anything else starts over.
		if (!drawnStrokes.every((s, i) => s === wanted[i])) {
			ctx.drawImage(loadedPage.cleanCanvas, 0, 0);
			drawnStrokes = [];
		}
		drawStrokes(ctx, loadedPage, strokes.slice(drawnStrokes.length));
		drawnStrokes = wanted;
		if (strokes.length > 0) renderDisplay();
	});

	function renderCursorHUD() {
		if (!cursorCanvas) return;

		const ctx = cursorCanvas.getContext('2d')!;
		ctx.clearRect(0, 0, intrinsicWidth, intrinsicHeight);

		if (!showCursor || !isActive) return;

		const tool = editorState.activeRedrawingTool;
		const r = editorState.brushSize / 2;
		const lineW = Math.max(1, intrinsicWidth * 0.001);

		if (tool === 'heal') {
			ctx.beginPath();
			ctx.arc(cursorX, cursorY, r, 0, Math.PI * 2);
			ctx.strokeStyle = '#10b981';
			ctx.lineWidth = lineW;
			ctx.setLineDash([Math.max(2, intrinsicWidth * 0.003), Math.max(2, intrinsicWidth * 0.003)]);
			ctx.stroke();

			ctx.beginPath();
			ctx.arc(cursorX, cursorY, Math.max(1, intrinsicWidth * 0.0015), 0, Math.PI * 2);
			ctx.fillStyle = '#10b981';
			ctx.fill();

			const innerR = r * editorState.healBrushHardness;
			if (editorState.healBrushHardness < 0.95) {
				ctx.beginPath();
				ctx.arc(cursorX, cursorY, innerR, 0, Math.PI * 2);
				ctx.strokeStyle = 'rgba(16, 185, 129, 0.3)';
				ctx.lineWidth = lineW * 0.5;
				ctx.setLineDash([]);
				ctx.stroke();
			}

			ctx.setLineDash([]);

			if (showSourceIndicator && editorState.healSourceMode === 'manual') {
				const crossSize = r * 0.4;
				ctx.beginPath();
				ctx.arc(sourceIndicatorX, sourceIndicatorY, r, 0, Math.PI * 2);
				ctx.strokeStyle = '#f59e0b';
				ctx.lineWidth = lineW;
				ctx.setLineDash([Math.max(2, intrinsicWidth * 0.003), Math.max(2, intrinsicWidth * 0.003)]);
				ctx.stroke();
				ctx.setLineDash([]);

				ctx.beginPath();
				ctx.moveTo(sourceIndicatorX - crossSize, sourceIndicatorY);
				ctx.lineTo(sourceIndicatorX + crossSize, sourceIndicatorY);
				ctx.moveTo(sourceIndicatorX, sourceIndicatorY - crossSize);
				ctx.lineTo(sourceIndicatorX, sourceIndicatorY + crossSize);
				ctx.strokeStyle = '#f59e0b';
				ctx.lineWidth = lineW * 1.5;
				ctx.stroke();

				ctx.beginPath();
				ctx.moveTo(sourceIndicatorX, sourceIndicatorY);
				ctx.lineTo(cursorX, cursorY);
				ctx.strokeStyle = 'rgba(245, 158, 11, 0.4)';
				ctx.lineWidth = lineW;
				ctx.setLineDash([4, 4]);
				ctx.stroke();
				ctx.setLineDash([]);
			}
		} else if (tool === 'clone') {
			if (editorState.isAltPressed) {
				const crossSize = r * 0.6;
				ctx.beginPath();
				ctx.arc(cursorX, cursorY, r, 0, Math.PI * 2);
				ctx.strokeStyle = '#a855f7';
				ctx.lineWidth = lineW * 1.5;
				ctx.stroke();

				ctx.beginPath();
				ctx.moveTo(cursorX - crossSize, cursorY);
				ctx.lineTo(cursorX + crossSize, cursorY);
				ctx.moveTo(cursorX, cursorY - crossSize);
				ctx.lineTo(cursorX, cursorY + crossSize);
				ctx.stroke();
				return;
			}

			ctx.beginPath();
			ctx.arc(cursorX, cursorY, r, 0, Math.PI * 2);
			ctx.strokeStyle = '#a855f7';
			ctx.lineWidth = lineW;
			ctx.setLineDash([Math.max(2, intrinsicWidth * 0.003), Math.max(2, intrinsicWidth * 0.003)]);
			ctx.stroke();

			ctx.beginPath();
			ctx.arc(cursorX, cursorY, Math.max(1, intrinsicWidth * 0.0015), 0, Math.PI * 2);
			ctx.fillStyle = '#a855f7';
			ctx.fill();

			ctx.setLineDash([]);

			if (editorState.cloneSource) {
				let currentDeltaX = cloneDeltaX;
				let currentDeltaY = cloneDeltaY;
				if (!isDrawing) {
					if (editorState.cloneDelta) {
						currentDeltaX = editorState.cloneDelta.x;
						currentDeltaY = editorState.cloneDelta.y;
					} else {
						currentDeltaX = editorState.cloneSource.x - cursorX;
						currentDeltaY = editorState.cloneSource.y - cursorY;
					}
				}

				const srcX = cursorX + currentDeltaX;
				const srcY = cursorY + currentDeltaY;
				const crossSize = r * 0.4;

				ctx.beginPath();
				ctx.arc(srcX, srcY, r, 0, Math.PI * 2);
				ctx.strokeStyle = '#a855f7';
				ctx.lineWidth = lineW;
				ctx.setLineDash([Math.max(2, intrinsicWidth * 0.003), Math.max(2, intrinsicWidth * 0.003)]);
				ctx.stroke();
				ctx.setLineDash([]);

				ctx.beginPath();
				ctx.moveTo(srcX - crossSize, srcY);
				ctx.lineTo(srcX + crossSize, srcY);
				ctx.moveTo(srcX, srcY - crossSize);
				ctx.lineTo(srcX, srcY + crossSize);
				ctx.strokeStyle = '#a855f7';
				ctx.lineWidth = lineW * 1.5;
				ctx.stroke();

				ctx.beginPath();
				ctx.moveTo(srcX, srcY);
				ctx.lineTo(cursorX, cursorY);
				ctx.strokeStyle = 'rgba(168, 85, 247, 0.4)';
				ctx.lineWidth = lineW;
				ctx.setLineDash([4, 4]);
				ctx.stroke();
				ctx.setLineDash([]);
			}
		}
	}

	function getIntrinsicCoordinates(clientX: number, clientY: number): { x: number; y: number } {
		if (!containerDiv) return { x: 0, y: 0 };
		const rect = containerDiv.getBoundingClientRect();
		const scaleX = intrinsicWidth / rect.width;
		const scaleY = intrinsicHeight / rect.height;
		return {
			x: (clientX - rect.left) * scaleX,
			y: (clientY - rect.top) * scaleY
		};
	}

	function applyHealAtPoint(point: { x: number; y: number }) {
		if (!loadedPage || !editOverlayCanvas || !activeOverlayImageData) return;
		const anchor = editorState.healSourceMode === 'manual' ? editorState.healSourceAnchor : null;
		const offset = anchor && { x: anchor.x - strokePoints[0].x, y: anchor.y - strokePoints[0].y };
		const { brushSize, healBrushHardness } = editorState;
		if (
			healAt(activeOverlayImageData, loadedPage.clean, point, offset, brushSize / 2, healBrushHardness)
		) {
			editOverlayCanvas.getContext('2d')!.putImageData(activeOverlayImageData, 0, 0);
			renderDisplay();
		}
	}

	function applyCloneAtPoint(point: { x: number; y: number }) {
		if (!editOverlayCanvas || !cloneSourceCanvas) return;
		const ctx = editOverlayCanvas.getContext('2d')!;
		const offset = { x: cloneDeltaX, y: cloneDeltaY };
		cloneAt(ctx, cloneSourceCanvas, point, offset, editorState.brushSize / 2);
		renderDisplay();
	}

	function handlePointerDown(e: PointerEvent) {
		if (!isActive || !isReady) return;
		if (e.target instanceof Element) e.target.setPointerCapture(e.pointerId);

		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		const tool = editorState.activeRedrawingTool;

		if (tool === 'heal') {
			if (e.ctrlKey) {
				editorState.healSourceMode = 'manual';
				editorState.healSourceAnchor = { x: coords.x, y: coords.y };
				sourceIndicatorX = coords.x;
				sourceIndicatorY = coords.y;
				showSourceIndicator = true;
				renderCursorHUD();
				return;
			}

			isDrawing = true;
			strokePoints = [coords];

			if (editOverlayCanvas) {
				const editCtx = editOverlayCanvas.getContext('2d')!;
				activeOverlayImageData = editCtx.getImageData(0, 0, editOverlayCanvas.width, editOverlayCanvas.height);
			}

			pendingSnapshot = historyManager.captureSnapshot(editorState.activePageId!);
			applyHealAtPoint(coords);
		} else if (tool === 'clone') {
			if (editorState.isAltPressed) {
				editorState.cloneSource = { x: coords.x, y: coords.y };
				editorState.initialCloneSource = { x: coords.x, y: coords.y };
				editorState.cloneDelta = null;
				renderCursorHUD();
				return;
			}

			if (!editorState.cloneSource) return;

			isDrawing = true;
			strokePoints = [coords];

			if (editorState.cloneAligned && editorState.cloneDelta) {
				cloneDeltaX = editorState.cloneDelta.x;
				cloneDeltaY = editorState.cloneDelta.y;
			} else {
				cloneDeltaX = editorState.cloneSource.x - coords.x;
				cloneDeltaY = editorState.cloneSource.y - coords.y;
				editorState.cloneDelta = { x: cloneDeltaX, y: cloneDeltaY };
			}

			if (editOverlayCanvas) {
				const { width, height } = editOverlayCanvas;
				const cloneSourceCtx = createStrokeCanvas(width, height);
				cloneSourceCtx.drawImage(editOverlayCanvas, 0, 0);
				cloneSourceCanvas = cloneSourceCtx.canvas;
			}

			pendingSnapshot = historyManager.captureSnapshot(editorState.activePageId!);
			applyCloneAtPoint(coords);
		}
	}

	function handlePointerMove(e: PointerEvent) {
		if (!isActive) return;
		showCursor = true;

		const coords = getIntrinsicCoordinates(e.clientX, e.clientY);
		cursorX = coords.x;
		cursorY = coords.y;

		const tool = editorState.activeRedrawingTool;

		if (tool === 'heal' && editorState.healSourceMode === 'manual' && editorState.healSourceAnchor) {
			showSourceIndicator = true;
			if (isDrawing && strokePoints.length > 0) {
				const firstPoint = strokePoints[0];
				const offsetX = editorState.healSourceAnchor.x - firstPoint.x;
				const offsetY = editorState.healSourceAnchor.y - firstPoint.y;
				sourceIndicatorX = coords.x + offsetX;
				sourceIndicatorY = coords.y + offsetY;
			} else {
				sourceIndicatorX = editorState.healSourceAnchor.x;
				sourceIndicatorY = editorState.healSourceAnchor.y;
			}
		}

		renderCursorHUD();

		if (!isDrawing) return;

		const lastPoint = strokePoints[strokePoints.length - 1];
		const dx = coords.x - lastPoint.x;
		const dy = coords.y - lastPoint.y;
		const dist = Math.sqrt(dx * dx + dy * dy);
		const stepSize = Math.max(editorState.brushSize * 0.1, 1);

		if (dist >= stepSize) {
			strokePoints.push(coords);
			if (tool === 'heal') {
				applyHealAtPoint(coords);
			} else if (tool === 'clone') {
				applyCloneAtPoint(coords);
			}
		}
	}

	function handlePointerUp(e: PointerEvent) {
		if (!isDrawing) return;
		if (e.target instanceof Element && e.target.hasPointerCapture(e.pointerId)) {
			e.target.releasePointerCapture(e.pointerId);
		}

		const tool = editorState.activeRedrawingTool;

		if (strokePoints.length > 0) {
			const lastCoord = getIntrinsicCoordinates(e.clientX, e.clientY);
			strokePoints.push(lastCoord);
			if (tool === 'heal') {
				applyHealAtPoint(lastCoord);
			} else if (tool === 'clone') {
				applyCloneAtPoint(lastCoord);
			}
		}

		isDrawing = false;
		if (strokePoints.length > 0 && editorState.activePage) {
			if (tool === 'heal') {
				const newStroke = {
					points: strokePoints,
					brushSize: editorState.brushSize,
					brushColor: editorState.brushColor,
					type: 'heal' as const,
					hardness: editorState.healBrushHardness,
					sourceMode: editorState.healSourceMode,
					sourceAnchor: editorState.healSourceAnchor ? { ...editorState.healSourceAnchor } : null
				};
				editorState.activePage.redrawingStrokes.push(newStroke);
			} else if (tool === 'clone') {
				const newStroke = {
					points: strokePoints,
					brushSize: editorState.brushSize,
					brushColor: editorState.brushColor,
					type: 'clone' as const,
					deltaX: cloneDeltaX,
					deltaY: cloneDeltaY
				};
				editorState.activePage.redrawingStrokes.push(newStroke);

				if (editorState.cloneAligned) {
					const lastPoint = strokePoints[strokePoints.length - 1];
					editorState.cloneSource = {
						x: lastPoint.x + cloneDeltaX,
						y: lastPoint.y + cloneDeltaY
					};
				}
			}

			if (pendingSnapshot) {
				historyManager.recordSnapshotChange(editorState.activePageId!, pendingSnapshot);
				pendingSnapshot = null;
			}

			// Painted while it was drawn.
			drawnStrokes = editorState.activePage.redrawingStrokes.map((s) => JSON.stringify(s));
			editorState.saveRedrawingStrokes();
		}

		strokePoints = [];
		activeOverlayImageData = null;
		cloneSourceCanvas = null;
	}

	function handlePointerEnter() {
		if (isActive) {
			showCursor = true;
		}
	}

	function handlePointerLeave() {
		showCursor = false;
		renderCursorHUD();
	}
</script>

<div
	bind:this={containerDiv}
	class="absolute top-0 left-0 h-full w-full"
	style="pointer-events: {isActive ? 'auto' : 'none'}; cursor: none; z-index: {isActive ? 45 : 39};"
	onpointerdown={handlePointerDown}
	onpointermove={handlePointerMove}
	onpointerup={handlePointerUp}
	onpointerenter={handlePointerEnter}
	onpointerleave={handlePointerLeave}
>
	{#if isSessionActive}
		<canvas
			bind:this={displayCanvas}
			width={intrinsicWidth}
			height={intrinsicHeight}
			class="absolute top-0 left-0 h-full w-full"
			style="pointer-events: none; image-rendering: auto;"
		></canvas>
	{/if}

	{#if isActive}
		<canvas
			bind:this={cursorCanvas}
			width={intrinsicWidth}
			height={intrinsicHeight}
			class="absolute top-0 left-0 h-full w-full"
			style="pointer-events: none; image-rendering: auto;"
		></canvas>
	{/if}
</div>

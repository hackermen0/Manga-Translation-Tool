<script lang="ts">
	import { BACKEND_URL } from '$lib/config';
	import { editorState, historyManager } from '$lib';
	import { healPatch, applyHealResult, findAutoSourceOffset } from '$lib/stores/HealEngine';
	import type { RedrawingStroke } from '$lib/stores/EditorTypes';

	let { intrinsicWidth, intrinsicHeight } = $props<{
		intrinsicWidth: number;
		intrinsicHeight: number;
	}>();


	let containerDiv: HTMLDivElement;
	let displayCanvas = $state<HTMLCanvasElement | undefined>(undefined);
	let cursorCanvas = $state<HTMLCanvasElement | undefined>(undefined);

	let originalPageCanvas: HTMLCanvasElement | null = null;
	let editOverlayCanvas: HTMLCanvasElement | null = null;
	let cloneSourceCanvas: HTMLCanvasElement | null = null;
	let originalImageData: Uint8ClampedArray | null = null;
	let activeOverlayImageData: ImageData | null = null;

	let pendingSnapshot: any = null;

	let isDrawing = $state(false);
	let cursorX = $state(0);
	let cursorY = $state(0);
	let showCursor = $state(false);
	let isReady = $state(false);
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

	let lastLoadedPageId: string | null = null;
	let lastLoadedUrl: string | null = null;

	$effect(() => {
		const page = editorState.activePage;
		if (!page || !isSessionActive) return;

		const pageId = page.pageId;
		const targetUrl = page.inpaintedUrl ?? page.originalUrl;

		if (pageId !== lastLoadedPageId || targetUrl !== lastLoadedUrl) {
			lastLoadedPageId = pageId;
			lastLoadedUrl = targetUrl;
			loadPageImage(targetUrl);
		}
	});

	function loadPageImage(imageUrl: string) {
		isReady = false;
		originalImageData = null;
		const img = new Image();
		img.crossOrigin = 'anonymous';
		img.onload = () => {
			const w = img.naturalWidth;
			const h = img.naturalHeight;

			originalPageCanvas = document.createElement('canvas');
			originalPageCanvas.width = w;
			originalPageCanvas.height = h;
			const origCtx = originalPageCanvas.getContext('2d')!;
			origCtx.drawImage(img, 0, 0);
			originalImageData = origCtx.getImageData(0, 0, w, h).data;

			editOverlayCanvas = document.createElement('canvas');
			editOverlayCanvas.width = w;
			editOverlayCanvas.height = h;
			const editCtx = editOverlayCanvas.getContext('2d')!;
			editCtx.drawImage(img, 0, 0);

			renderDisplay();
			isReady = true;
		};
		img.src = `${BACKEND_URL}${imageUrl}`;
	}

	function renderDisplay() {
		if (!displayCanvas || !editOverlayCanvas) return;
		const ctx = displayCanvas.getContext('2d')!;
		ctx.clearRect(0, 0, intrinsicWidth, intrinsicHeight);
		ctx.drawImage(editOverlayCanvas, 0, 0);
	}

	function resetCanvas() {
		if (!editOverlayCanvas || !originalPageCanvas) return;
		const editCtx = editOverlayCanvas.getContext('2d')!;
		editCtx.drawImage(originalPageCanvas, 0, 0);
	}

	let lastStrokesJson = '';

	$effect(() => {
		const page = editorState.activePage;
		if (!page || !isReady || !editOverlayCanvas || !originalPageCanvas || !originalImageData)
			return;

		const currentStrokesJson = JSON.stringify(page.redrawingStrokes);
		if (currentStrokesJson === lastStrokesJson) return;
		lastStrokesJson = currentStrokesJson;

		resetCanvas();

		const editCtx = editOverlayCanvas.getContext('2d')!;
		const w = editOverlayCanvas.width;
		const h = editOverlayCanvas.height;

		page.redrawingStrokes.forEach((stroke) => {
			if (stroke.type === 'eraser') {
				if (stroke.points.length < 1) return;
				editCtx.beginPath();
				editCtx.moveTo(stroke.points[0].x, stroke.points[0].y);
				for (let i = 1; i < stroke.points.length; i++) {
					editCtx.lineTo(stroke.points[i].x, stroke.points[i].y);
				}
				editCtx.lineWidth = stroke.brushSize;
				editCtx.strokeStyle = stroke.brushColor || '#ffffff';
				editCtx.lineCap = 'round';
				editCtx.lineJoin = 'round';
				editCtx.stroke();
			} else if (stroke.type === 'restore') {
				if (stroke.points.length < 1) return;
				const maskCanvas = document.createElement('canvas');
				maskCanvas.width = w;
				maskCanvas.height = h;
				const maskCtx = maskCanvas.getContext('2d')!;

				maskCtx.beginPath();
				maskCtx.moveTo(stroke.points[0].x, stroke.points[0].y);
				for (let i = 1; i < stroke.points.length; i++) {
					maskCtx.lineTo(stroke.points[i].x, stroke.points[i].y);
				}
				maskCtx.lineWidth = stroke.brushSize;
				maskCtx.strokeStyle = 'white';
				maskCtx.lineCap = 'round';
				maskCtx.lineJoin = 'round';
				maskCtx.stroke();

				maskCtx.globalCompositeOperation = 'source-in';
				maskCtx.drawImage(originalPageCanvas!, 0, 0, w, h);

				editCtx.drawImage(maskCanvas, 0, 0, w, h);
			} else if (stroke.type === 'heal') {
				const overlayImageData = editCtx.getImageData(0, 0, w, h);
				const overlayData = overlayImageData.data;
				const radius = stroke.brushSize / 2;
				const hardness = stroke.hardness ?? 0.75;
				const sourceMode = stroke.sourceMode ?? 'auto';
				const sourceAnchor = stroke.sourceAnchor ?? null;

				stroke.points.forEach((coords) => {
					let sourceX: number;
					let sourceY: number;

					if (sourceMode === 'manual' && sourceAnchor) {
						const firstPoint = stroke.points[0];
						const offsetX = sourceAnchor.x - firstPoint.x;
						const offsetY = sourceAnchor.y - firstPoint.y;
						sourceX = coords.x + offsetX;
						sourceY = coords.y + offsetY;
					} else {
						const autoSource = findAutoSourceOffset(
							originalImageData!,
							Math.round(coords.x),
							Math.round(coords.y),
							Math.round(radius),
							w,
							h
						);
						sourceX = autoSource.sourceX;
						sourceY = autoSource.sourceY;
					}

					sourceX = Math.max(radius + 1, Math.min(w - radius - 1, sourceX));
					sourceY = Math.max(radius + 1, Math.min(h - radius - 1, sourceY));

					const result = healPatch(
						originalImageData!,
						overlayData,
						sourceX,
						sourceY,
						coords.x,
						coords.y,
						Math.round(radius),
						hardness,
						w,
						h
					);

					if (result) {
						applyHealResult(overlayImageData.data, w, result);
					}
				});
				editCtx.putImageData(overlayImageData, 0, 0);
			} else if (stroke.type === 'clone') {
				if (stroke.points.length < 1) return;
				const strokeDeltaX = stroke.deltaX ?? 0;
				const strokeDeltaY = stroke.deltaY ?? 0;
				const brushRadius = stroke.brushSize / 2;

				const strokeSourceCanvas = document.createElement('canvas');
				strokeSourceCanvas.width = w;
				strokeSourceCanvas.height = h;
				const strokeSourceCtx = strokeSourceCanvas.getContext('2d')!;
				strokeSourceCtx.drawImage(editOverlayCanvas!, 0, 0);

				for (const coords of stroke.points) {
					editCtx.save();
					editCtx.beginPath();
					editCtx.arc(coords.x, coords.y, brushRadius, 0, Math.PI * 2);
					editCtx.clip();

					editCtx.drawImage(
						strokeSourceCanvas,
						coords.x + strokeDeltaX - brushRadius,
						coords.y + strokeDeltaY - brushRadius,
						brushRadius * 2,
						brushRadius * 2,
						coords.x - brushRadius,
						coords.y - brushRadius,
						brushRadius * 2,
						brushRadius * 2
					);
					editCtx.restore();
				}
			}
		});

		renderDisplay();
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

	function applyHealAtPoint(destX: number, destY: number) {
		if (!originalPageCanvas || !editOverlayCanvas) return;

		const editCtx = editOverlayCanvas.getContext('2d')!;
		const w = originalPageCanvas.width;
		const h = originalPageCanvas.height;
		const radius = editorState.brushSize / 2;

		const overlayImageData = activeOverlayImageData ?? editCtx.getImageData(0, 0, w, h);
		const overlayData = overlayImageData.data;

		let sourceX: number;
		let sourceY: number;

		if (editorState.healSourceMode === 'manual' && editorState.healSourceAnchor) {
			if (strokePoints.length > 0) {
				const firstPoint = strokePoints[0];
				const offsetX = editorState.healSourceAnchor.x - firstPoint.x;
				const offsetY = editorState.healSourceAnchor.y - firstPoint.y;
				sourceX = destX + offsetX;
				sourceY = destY + offsetY;
			} else {
				sourceX = editorState.healSourceAnchor.x;
				sourceY = editorState.healSourceAnchor.y;
			}
		} else {
			const autoSource = findAutoSourceOffset(
				originalImageData!,
				Math.round(destX),
				Math.round(destY),
				Math.round(radius),
				w,
				h
			);
			sourceX = autoSource.sourceX;
			sourceY = autoSource.sourceY;
		}

		sourceX = Math.max(radius + 1, Math.min(w - radius - 1, sourceX));
		sourceY = Math.max(radius + 1, Math.min(h - radius - 1, sourceY));

		const result = healPatch(
			originalImageData!,
			overlayData,
			sourceX,
			sourceY,
			destX,
			destY,
			Math.round(radius),
			editorState.healBrushHardness,
			w,
			h
		);

		if (result) {
			applyHealResult(overlayImageData.data, w, result);
			editCtx.putImageData(overlayImageData, 0, 0);
			renderDisplay();
		}
	}

	function applyCloneAtPoint(destX: number, destY: number) {
		if (!editOverlayCanvas || !cloneSourceCanvas) return;

		const editCtx = editOverlayCanvas.getContext('2d')!;
		const brushRadius = editorState.brushSize / 2;

		editCtx.save();
		editCtx.beginPath();
		editCtx.arc(destX, destY, brushRadius, 0, Math.PI * 2);
		editCtx.clip();

		editCtx.drawImage(
			cloneSourceCanvas,
			destX + cloneDeltaX - brushRadius,
			destY + cloneDeltaY - brushRadius,
			brushRadius * 2,
			brushRadius * 2,
			destX - brushRadius,
			destY - brushRadius,
			brushRadius * 2,
			brushRadius * 2
		);
		editCtx.restore();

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
			applyHealAtPoint(coords.x, coords.y);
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
				cloneSourceCanvas = document.createElement('canvas');
				cloneSourceCanvas.width = editOverlayCanvas.width;
				cloneSourceCanvas.height = editOverlayCanvas.height;
				const cloneSourceCtx = cloneSourceCanvas.getContext('2d')!;
				cloneSourceCtx.drawImage(editOverlayCanvas, 0, 0);
			}

			pendingSnapshot = historyManager.captureSnapshot(editorState.activePageId!);
			applyCloneAtPoint(coords.x, coords.y);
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
				applyHealAtPoint(coords.x, coords.y);
			} else if (tool === 'clone') {
				applyCloneAtPoint(coords.x, coords.y);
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
			if (tool === 'heal') {
				applyHealAtPoint(lastCoord.x, lastCoord.y);
			} else if (tool === 'clone') {
				applyCloneAtPoint(lastCoord.x, lastCoord.y);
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

			lastStrokesJson = JSON.stringify(editorState.activePage.redrawingStrokes);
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
	{#if isSessionActive && isReady}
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

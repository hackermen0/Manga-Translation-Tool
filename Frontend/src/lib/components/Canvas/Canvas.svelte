<script lang="ts">
	import Upload from '@lucide/svelte/icons/upload';
	import Plus from '@lucide/svelte/icons/plus';
	import { Button } from '$lib';
	import { imageState, zoomState, layerStateManager, editorState } from '$lib';
	import { Open } from '$lib';
	import { tick, untrack } from 'svelte';
	import BubbleOverlay from './BubbleOverlay.svelte';
	import DetectionToolbar from './Toolbar/DetectionToolbar.svelte';
	import RedrawingOverlay from './RedrawingOverlay.svelte';
	import RedrawingCanvasOverlay from './RedrawingCanvasOverlay.svelte';
	import RedrawingToolbar from './Toolbar/RedrawingToolbar.svelte';
	import TypesettingOverlay from './TypesettingOverlay.svelte';
	import TypesettingToolbar from './Toolbar/TypesettingToolbar.svelte';
	import QualityOverlay from './QualityOverlay.svelte';
	import { BACKEND_URL } from '$lib/config';
	import { exportPage, exportPagesAsZip } from '$lib/export/exportPages';
	import { chapterFileName } from '$lib/export/fileName';

	let sortedLayers = $derived([...layerStateManager.layerList].sort((a, b) => a.zIndex - b.zIndex));
	let hasImages = $derived(sortedLayers.some((l) => l.imageID && imageState.images[l.imageID]));

	let scrollContainer: HTMLDivElement | undefined = $state();
	let containerWidth = $state(0);
	let containerHeight = $state(0);
	let pageElement: HTMLDivElement | undefined = $state();
	let isPanning = false;
	let panned = 0; // px since the button went down
	let wheelPoint: { x: number; y: number } | null = null;

	$effect(() => {
		const activePage = editorState.activePage;
		if (!activePage) return;

		const inpaintedUrl = activePage.inpaintedUrl;
		const originalUrl = activePage.originalUrl;
		const originalFilename = activePage.originalFilename;
		const activeSession = editorState.activeSession;

		untrack(() => {
			const showInpainted = activeSession === 'redrawing' || activeSession === 'typesetting';
			const targetURL = `${BACKEND_URL}${showInpainted && inpaintedUrl ? inpaintedUrl : originalUrl}`;
			const existingOriginalLayer = layerStateManager.layerList.find(
				(l) => l.name === 'Original Image'
			);

			if (!existingOriginalLayer) {
				const img = new Image();
				img.onload = () => {
					const newImageID = imageState.addImage({
						name: originalFilename,
						type: 'image/png',
						size: 0,
						lastModified: Date.now(),
						imageURL: targetURL,
						width: img.naturalWidth,
						height: img.naturalHeight
					});

					const newImageLayerID = layerStateManager.addLayer('Original Image', 'image');
					layerStateManager.setLayerImage(newImageLayerID, newImageID);
					layerStateManager.selectLayer(newImageLayerID);
				};
				img.src = targetURL;
			} else if (existingOriginalLayer.imageID) {
				const currentImg = imageState.images[existingOriginalLayer.imageID];
				if (currentImg && currentImg.imageURL !== targetURL) {
					const img = new Image();
					img.onload = () => {
						currentImg.imageURL = targetURL;
						currentImg.width = img.naturalWidth;
						currentImg.height = img.naturalHeight;
						currentImg.lastModified = Date.now();
					};
					img.src = targetURL;
				}
			}
		});
	});

	let canvasDimensions = $derived.by(() => {
		let maxWidth = 0;
		let maxHeight = 0;

		for (const layer of layerStateManager.layerList) {
			if (layer.imageID && imageState.images[layer.imageID]) {
				const img = imageState.images[layer.imageID];
				if (img.width > maxWidth) maxWidth = img.width;
				if (img.height > maxHeight) maxHeight = img.height;
			}
		}

		return { width: maxWidth, height: maxHeight };
	});

	let baseScale = $derived.by(() => {
		if (
			canvasDimensions.width === 0 ||
			canvasDimensions.height === 0 ||
			containerWidth === 0 ||
			containerHeight === 0
		)
			return 1;

		const widthRatio = (containerWidth - 40) / canvasDimensions.width;
		const heightRatio = (containerHeight - 40) / canvasDimensions.height;

		const fitScale = Math.min(widthRatio, heightRatio);
		return Math.min(fitScale, 1);
	});

	let displayWidth = $derived(canvasDimensions.width * baseScale * (zoomState.zoomLevel / 100));
	let displayHeight = $derived(canvasDimensions.height * baseScale * (zoomState.zoomLevel / 100));

	// Caught before the overlays see it, so dragging the page never edits it.
	function handlePointerDown(e: PointerEvent) {
		if (e.button === 2 || e.button === 1) {
			isPanning = true;
			panned = 0;
			e.stopPropagation();
		}
	}

	function handleMouseDown(e: MouseEvent) {
		// Keep the browser's own middle-button scrolling out of the way.
		if (e.button === 1) e.preventDefault();
	}

	function handleMouseMove(e: MouseEvent) {
		if (!isPanning || !scrollContainer) return;
		panned += Math.abs(e.movementX) + Math.abs(e.movementY);
		scrollContainer.scrollLeft -= e.movementX;
		scrollContainer.scrollTop -= e.movementY;
	}

	function handleMouseUp() {
		isPanning = false;
	}

	function handleMouseWheel(e: WheelEvent) {
		e.preventDefault(); // the wheel zooms; it must not scroll as well
		if (e.deltaY === 0) return;
		wheelPoint = { x: e.clientX, y: e.clientY };
		if (e.deltaY < 0) {
			zoomState.zoomIn(5);
		} else {
			zoomState.zoomOut(5);
		}
	}

	// Zooming keeps the point under the mouse in place, or the middle of the
	// view when it comes from the zoom buttons.
	$effect.pre(() => {
		zoomState.zoomLevel;
		untrack(() => {
			const container = scrollContainer;
			const page = pageElement;
			if (!container || !page) return;

			const view = container.getBoundingClientRect();
			const point = wheelPoint ?? {
				x: view.left + view.width / 2,
				y: view.top + view.height / 2
			};
			wheelPoint = null;
			const before = page.getBoundingClientRect();
			const anchorX = (point.x - before.left) / before.width;
			const anchorY = (point.y - before.top) / before.height;

			tick().then(() => {
				const after = page.getBoundingClientRect();
				container.scrollLeft += after.left + anchorX * after.width - point.x;
				container.scrollTop += after.top + anchorY * after.height - point.y;
			});
		});
	});

	// Caught first as well: a right click may mean something to an overlay, but the end of
	// dragging the page doesn't.
	function handleContextMenu(e: MouseEvent) {
		e.preventDefault();
		if (panned > 4) e.stopPropagation();
	}

	async function exportCompositedPage() {
		const activePage = editorState.activePage;
		if (!activePage) return;

		try {
			await exportPage(
				editorState.workspaceId,
				activePage,
				editorState.qcMode === 'onion'
					? { mode: 'onion', blendPercent: editorState.qcBlendValue }
					: { mode: 'split', splitPercent: editorState.qcSplitPercentage }
			);
		} catch (error) {
			console.error('Single page export failed:', error);
			alert('Export failed: ' + error);
		}
	}

	async function exportAllPagesAsZip() {
		if (editorState.pages.length === 0) {
			alert('No pages available to export.');
			return;
		}
		const name = chapterFileName(editorState.series?.name, editorState.workspaceName);
		await exportPagesAsZip(editorState.workspaceId, editorState.pages, name);
	}

	$effect(() => {
		editorState.exportHandler = exportCompositedPage;
		editorState.exportAllHandler = exportAllPagesAsZip;
		return () => {
			if (editorState.exportHandler === exportCompositedPage) {
				editorState.exportHandler = null;
			}
			if (editorState.exportAllHandler === exportAllPagesAsZip) {
				editorState.exportAllHandler = null;
			}
		};
	});
</script>

<svelte:window onmousemove={handleMouseMove} onmouseup={handleMouseUp} />

<div class="bg-secondary flex h-full w-full flex-col overflow-hidden">
	{#if hasImages}
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<div
			bind:this={scrollContainer}
			bind:clientWidth={containerWidth}
			bind:clientHeight={containerHeight}
			class="relative flex h-full w-full flex-1 cursor-grab overflow-auto active:cursor-grabbing"
			onpointerdowncapture={handlePointerDown}
			onmousedown={handleMouseDown}
			oncontextmenucapture={handleContextMenu}
			onwheel={handleMouseWheel}
		>
			<div
				bind:this={pageElement}
				class="relative m-auto flex-shrink-0 bg-white shadow-lg"
				style="width: {displayWidth}px; height: {displayHeight}px;"
			>
				{#each sortedLayers as layer (layer.id)}
					{#if layer.visibility && layer.imageID && imageState.images[layer.imageID]}
						{@const image = imageState.images[layer.imageID]}
						<!-- Sized as a share of the page, so it zooms along with the overlays. -->
						<img
							src={image.imageURL}
							alt={layer.name}
							draggable="false"
							class="absolute top-1/2 left-1/2 max-w-none"
							style="
                                    transform: translate(-50%, -50%);
                                    opacity: {layer.opacity / 100}; 
                                    pointer-events: {layer.locked ? 'none' : 'auto'};
                                    width: {(100 * image.width) / canvasDimensions.width}%;
                                    height: {(100 * image.height) / canvasDimensions.height}%;
                                "
						/>
					{/if}
				{/each}

				{#if editorState.activeSession === 'detection' || editorState.activeSession === 'translation'}
					<BubbleOverlay
						intrinsicWidth={canvasDimensions.width}
						intrinsicHeight={canvasDimensions.height}
					/>
				{/if}

				{#if editorState.activeSession === 'redrawing' || editorState.activeSession === 'typesetting'}
					<RedrawingOverlay
						intrinsicWidth={canvasDimensions.width}
						intrinsicHeight={canvasDimensions.height}
					/>
					<RedrawingCanvasOverlay
						intrinsicWidth={canvasDimensions.width}
						intrinsicHeight={canvasDimensions.height}
					/>
				{/if}

				{#if editorState.activeSession === 'typesetting'}
					<TypesettingOverlay
						intrinsicWidth={canvasDimensions.width}
						intrinsicHeight={canvasDimensions.height}
					/>
				{/if}

				{#if editorState.activeSession === 'quality'}
					<QualityOverlay
						intrinsicWidth={canvasDimensions.width}
						intrinsicHeight={canvasDimensions.height}
					/>
				{/if}
			</div>
		</div>

		{#if editorState.activeSession === 'detection'}
			<DetectionToolbar />
		{/if}

		{#if editorState.activeSession === 'redrawing'}
			<RedrawingToolbar />
		{/if}

		{#if editorState.activeSession === 'typesetting'}
			<TypesettingToolbar />
		{/if}
	{:else}
		<div class="flex h-full flex-col items-center justify-center gap-3 text-ink">
			<div
				class="flex aspect-square w-32 items-center justify-center rounded-lg border-3 border-dashed border-line-heavy text-faint"
			>
				<Upload size={48} />
			</div>
			<p class="text-center text-lg font-semibold">Import Manga Page</p>
			<p class="text-center text-base font-semibold text-muted">
				Upload a manga page to start translating
			</p>
			<div class="flex flex-row items-center justify-center gap-3">
				<Open buttonName={'Upload Image'} variant={'default'} icon={Upload} />
				<Button icon={Plus} variant={'outline'}>Create New Project</Button>
			</div>
		</div>
	{/if}
</div>

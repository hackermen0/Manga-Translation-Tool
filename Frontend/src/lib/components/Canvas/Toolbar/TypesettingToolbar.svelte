<script lang="ts">
	import Scissors from '@lucide/svelte/icons/scissors';
	import MousePointer2 from '@lucide/svelte/icons/mouse-pointer-2';
	import Move from '@lucide/svelte/icons/move';
	import Type from '@lucide/svelte/icons/type';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { editorState, DEFAULT_TYPESET_STYLE } from '$lib/stores/Editor.svelte';
	import type { MangaBubble } from '$lib/stores/Editor.svelte';
	import type { Point } from '$lib/stores/EditorTypes';
	import Scan from '@lucide/svelte/icons/scan-line';
	import { historyManager } from '$lib';
	import { centreOf } from '$lib/export/textLayout';
	import { directionOf, rejoin, splitInTwo, splitShape } from '$lib/export/splitShape';

	let isSplitting = $state(false);
	let splitText1 = $state('');
	let splitText2 = $state('');
	let splitDirection = $state<'vertical' | 'horizontal'>('vertical');

	let activeBubble = $derived(
		editorState.activePage?.bubbles.find((b) => b.id === editorState.activeBubbleId)
	);

	function handleStartSplit() {
		if (!activeBubble) return;
		[splitText1, splitText2] = splitInTwo(activeBubble.en_text || '');
		splitDirection = directionOf(activeBubble.points);
		isSplitting = true;
	}

	async function handleConfirmSplit() {
		if (!activeBubble || !editorState.activePage) return;

		const page = editorState.activePage;
		historyManager.recordState(page.pageId);
		const [points1, points2] = splitShape(activeBubble.points, splitDirection);

		const originalId = activeBubble.id;
		const newId = Math.max(...page.bubbles.map((b) => b.id), 0) + 1;

		const bubble1: MangaBubble = {
			id: originalId,
			points: points1,
			ja_text: activeBubble.ja_text,
			en_text: splitText1,
			is_sfx: activeBubble.is_sfx,
			typeset: activeBubble.typeset ? { ...activeBubble.typeset } : { ...DEFAULT_TYPESET_STYLE }
		};

		const bubble2: MangaBubble = {
			id: newId,
			points: points2,
			ja_text: '',
			en_text: splitText2,
			is_sfx: activeBubble.is_sfx,
			typeset: activeBubble.typeset ? { ...activeBubble.typeset } : { ...DEFAULT_TYPESET_STYLE }
		};

		const index = page.bubbles.findIndex((b) => b.id === originalId);
		if (index !== -1) {
			page.bubbles.splice(index, 1, bubble1, bubble2);
			editorState.activeBubbleId = bubble1.id;
		}

		isSplitting = false;
		await editorState.saveTypesetting();
		await editorState.saveBubbles();
	}

	/** The bubble that the selected one was cut from, and their outline before that. */
	let otherHalf = $derived.by(() => {
		if (!activeBubble) return null;
		for (const bubble of editorState.activePage?.bubbles ?? []) {
			if (bubble.id === activeBubble.id) continue;
			const outline = rejoin(activeBubble.points, bubble.points);
			if (outline) return { bubble, outline };
		}
		return null;
	});

	/** Cuts two halves again where the bubbles really meet. Their texts and styles stay. */
	async function handleCutAgain() {
		if (!activeBubble || !otherHalf || !editorState.activePage) return;
		historyManager.recordState(editorState.activePage.pageId);
		const { bubble: other, outline } = otherHalf;
		const [first, second] = splitShape(outline, directionOf(outline));
		const [here, there] = [activeBubble.points, other.points].map(centreOf);
		const far = (points: Point[], to: Point) => {
			const { x, y } = centreOf(points);
			return Math.hypot(x - to.x, y - to.y);
		};
		const isFirst = far(first, here) + far(second, there) <= far(second, here) + far(first, there);
		activeBubble.points = isFirst ? first : second;
		other.points = isFirst ? second : first;
		for (const bubble of [activeBubble, other]) {
			// Text that was moved to make up for the wrong shape belongs in the middle again
			if (bubble.typeset) Object.assign(bubble.typeset, { offsetX: 0, offsetY: 0 });
		}
		await editorState.saveTypesetting();
		await editorState.saveBubbles();
	}
</script>

{#if editorState.activeSession === 'typesetting'}
	<div class="absolute bottom-6 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2 z-50">
		<!-- Popover options overlay -->
		{#if isSplitting && activeBubble}
			<div class="bg-surface/95 backdrop-blur-md border border-line rounded-xl shadow-2xl p-4 w-80 flex flex-col gap-3 mb-2 animate-in fade-in slide-in-from-bottom-2 duration-200 select-none">
				<p class="font-semibold text-sm text-ink">Split Speech Bubble</p>
				
				<!-- Bubble 1 Text -->
				<div class="flex flex-col gap-1">
					<span class="text-[10px] font-bold uppercase text-faint">Read first ({splitDirection === 'vertical' ? 'top' : 'right'})</span>
					<textarea
						bind:value={splitText1}
						class="border-line w-full resize-none rounded-lg border bg-surface px-2 py-1.5 text-xs text-ink focus:outline-accent focus:ring-1 focus:ring-accent"
						rows="2"
						placeholder="Text for first bubble..."
					></textarea>
				</div>

				<!-- Bubble 2 Text -->
				<div class="flex flex-col gap-1">
					<span class="text-[10px] font-bold uppercase text-faint">Read second ({splitDirection === 'vertical' ? 'bottom' : 'left'})</span>
					<textarea
						bind:value={splitText2}
						class="border-line w-full resize-none rounded-lg border bg-surface px-2 py-1.5 text-xs text-ink focus:outline-accent focus:ring-1 focus:ring-accent"
						rows="2"
						placeholder="Text for second bubble..."
					></textarea>
				</div>

				<!-- Split Direction -->
				<div class="flex flex-col gap-1">
					<span class="text-[10px] font-bold uppercase text-faint">Split Direction</span>
					<div class="flex flex-row gap-2 border border-line rounded-lg p-0.5 bg-sunken">
						<button
							onclick={() => splitDirection = 'vertical'}
							class="flex-1 py-1 text-xs font-medium rounded-md transition-colors {splitDirection === 'vertical' ? 'bg-accent text-on-accent shadow-sm' : 'text-muted hover:bg-well hover:text-strong'}"
						>
							Top / Bottom
						</button>
						<button
							onclick={() => splitDirection = 'horizontal'}
							class="flex-1 py-1 text-xs font-medium rounded-md transition-colors {splitDirection === 'horizontal' ? 'bg-accent text-on-accent shadow-sm' : 'text-muted hover:bg-well hover:text-strong'}"
						>
							Left / Right
						</button>
					</div>
				</div>

				<!-- Action Buttons -->
				<div class="flex flex-row gap-2 mt-1">
					<button
						onclick={handleConfirmSplit}
						class="flex-1 py-1.5 bg-accent text-on-accent text-xs font-semibold rounded-lg hover:bg-accent/90 transition-colors shadow-sm cursor-pointer"
					>
						Confirm
					</button>
					<button
						onclick={() => isSplitting = false}
						class="flex-1 py-1.5 border border-line text-soft text-xs font-semibold rounded-lg hover:bg-sunken transition-colors cursor-pointer"
					>
						Cancel
					</button>
				</div>
			</div>
		{/if}

		<!-- Main Toolbar Bar -->
		<div class="bg-surface px-3 py-2 rounded-xl shadow-2xl border border-line flex flex-row items-center gap-2">
			<button 
				onclick={() => editorState.setTypesettingTool('select')}
				class="p-2 rounded-lg transition-colors {editorState.activeTypesettingTool === 'select' ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well hover:text-strong'}"
				title="Select Bubble"
			>
				<MousePointer2 class="w-5 h-5" />
			</button>

			<button 
				onclick={() => editorState.setTypesettingTool('drag')}
				class="p-2 rounded-lg transition-colors {editorState.activeTypesettingTool === 'drag' ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well hover:text-strong'}"
				title="Move Text Position"
			>
				<Move class="w-5 h-5" />
			</button>

			<button 
				onclick={() => editorState.setTypesettingTool('text')}
				class="p-2 rounded-lg transition-colors {editorState.activeTypesettingTool === 'text' ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well hover:text-strong'}"
				title="Add Text Box"
			>
				<Type class="w-5 h-5" />
			</button>

			<button 
				onclick={() => editorState.setTypesettingTool('edit')}
				class="p-2 rounded-lg transition-colors {editorState.activeTypesettingTool === 'edit' ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well hover:text-strong'}"
				title="Edit Bubble Outline (double-click the outline to add a point, right-click a point to delete it)"
			>
				<Pencil class="w-5 h-5" />
			</button>

			<button 
				onclick={() => editorState.setTypesettingTool('delete')}
				class="p-2 rounded-lg transition-colors {editorState.activeTypesettingTool === 'delete' ? 'bg-danger-tint text-danger' : 'text-muted hover:bg-danger-soft hover:text-danger'}"
				title="Delete Text Box"
			>
				<Trash2 class="w-5 h-5" />
			</button>

			<div class="w-px h-6 bg-control-strong my-auto mx-1"></div>

			<button 
				onclick={handleStartSplit}
				class="p-2 rounded-lg transition-colors flex items-center gap-2 {isSplitting ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well hover:text-strong'}"
				title="Split Selected Bubble"
				disabled={!activeBubble}
			>
				<Scissors class="w-5 h-5" />
				<span class="text-xs font-medium pr-1 whitespace-nowrap">Split Bubble</span>
			</button>
			{#if otherHalf}
				<button
					onclick={handleCutAgain}
					class="p-2 rounded-lg transition-colors flex items-center gap-2 text-muted hover:bg-well hover:text-strong"
					title="Cut these two bubbles again, where they really meet"
				>
					<Scan class="w-5 h-5" />
					<span class="text-xs font-medium pr-1 whitespace-nowrap">Fix Cut</span>
				</button>
			{/if}
			{#if !activeBubble}
				<span class="text-[10px] text-faint italic px-2">Select a bubble on canvas to split</span>
			{/if}
		</div>
	</div>
{/if}

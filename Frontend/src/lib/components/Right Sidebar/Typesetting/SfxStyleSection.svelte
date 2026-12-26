<script lang="ts">
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import { Button, editorState, historyManager } from '$lib';
	import { currentFill, withFill, type SfxFill } from '$lib/sfx/style';
	import SfxSwitch from '../SfxSwitch.svelte';
	import type { SfxStyle } from '$lib/stores/EditorTypes';
	import type { PageSnapshot } from '$lib/stores/History.svelte';

	const FILLS: { value: SfxFill; label: string }[] = [
		{ value: 'black', label: 'Black' },
		{ value: 'dots', label: 'Dots' },
		{ value: 'grey', label: 'Grey' },
		{ value: 'white', label: 'White' }
	];
	const ARRANGEMENTS: { value: NonNullable<SfxStyle['arrange']>; label: string }[] = [
		{ value: 'auto', label: 'Auto' },
		{ value: 'stacked', label: 'Stacked' },
		{ value: 'across', label: 'Across' },
		{ value: 'rotated', label: 'Turned' }
	];

	let page = $derived(editorState.activePage);
	let bubble = $derived(page?.bubbles.find((b) => b.id === editorState.activeBubbleId));
	let sfx = $derived(bubble?.typeset?.sfx);
	let marked = $derived(page?.bubbles.filter((b) => b.is_sfx) ?? []);

	// Taken at the first movement of a slider, so that a whole drag is one undo step.
	let before: PageSnapshot | null = null;

	function change(changes: Partial<SfxStyle>) {
		if (!page || !sfx) return;
		before ??= historyManager.captureSnapshot(page.pageId);
		Object.assign(sfx, changes);
	}

	function finish() {
		if (page && before) historyManager.recordSnapshotChange(page.pageId, before);
		before = null;
		editorState.saveTypesetting();
	}

	function choose(changes: Partial<SfxStyle>) {
		change(changes);
		finish();
	}

	function usePlainText() {
		if (!page || !bubble?.typeset) return;
		historyManager.recordState(page.pageId);
		bubble.typeset.sfx = null;
		editorState.saveTypesetting();
	}
</script>

{#snippet slider(
	label: string,
	value: number,
	[min, max, step]: [number, number, number],
	shown: string,
	apply: (value: number) => Partial<SfxStyle>
)}
	<label class="flex flex-col gap-1.5">
		<span class="flex items-center justify-between text-xs font-semibold text-muted">
			{label}
			<span class="text-accent-ink font-bold">{shown}</span>
		</span>
		<input
			type="range"
			{min}
			{max}
			{step}
			{value}
			oninput={(e) => change(apply(Number(e.currentTarget.value)))}
			onchange={finish}
			class="accent-accent w-full"
		/>
	</label>
{/snippet}

{#snippet choices(
	label: string,
	options: { value: string; label: string }[],
	current: string,
	pick: (value: any) => void
)}
	<div class="flex flex-col gap-1.5" role="group" aria-label={label}>
		<span class="text-xs font-semibold text-muted">{label}</span>
		<div class="border-primary-border flex flex-row rounded-lg border-2 bg-sunken p-0.5">
			{#each options as option (option.value)}
				<button
					onclick={() => pick(option.value)}
					aria-pressed={current === option.value}
					class="flex-1 rounded-md py-1.5 text-xs font-semibold transition-colors {current ===
					option.value
						? 'bg-accent text-on-accent shadow-sm'
						: 'text-muted hover:bg-well'}"
				>
					{option.label}
				</button>
			{/each}
		</div>
	</div>
{/snippet}

{#if bubble}
	<div class="flex flex-col gap-3 px-1">
		<div class="flex items-center justify-between">
			<p class="text-sm font-semibold text-ink">Sound effect</p>
			<SfxSwitch />
		</div>

		{#if bubble.is_sfx}
			<Button
				class="flex w-full items-center justify-center gap-2"
				onclick={() => editorState.matchSfx([bubble.id], true)}
				disabled={editorState.isMatchingSfx}
			>
				{#if editorState.isMatchingSfx}
					<Loader2 class="h-4 w-4 animate-spin" />
					Matching...
				{:else}
					<Sparkles class="h-4 w-4" />
					{sfx ? 'Match original again' : 'Match original'}
				{/if}
			</Button>
		{/if}
		{#if marked.length > 0}
			<Button
				variant="outline"
				class="border-primary-border w-full border-2"
				onclick={() => editorState.matchSfx(marked.map((b) => b.id))}
				disabled={editorState.isMatchingSfx}
			>
				Match all on page ({marked.length})
			</Button>
		{/if}

		{#if sfx}
			{#if !bubble.en_text?.trim()}
				<p class="text-xs text-warn">Type the English sound above to see it on the page.</p>
			{:else}
				<p class="text-xs text-muted">Press Enter in the text above to start a new line.</p>
			{/if}
			{@render choices('Fill', FILLS, currentFill(sfx), (fill) => choose(withFill(sfx, fill)))}
			{#if sfx.fill === 'tone'}
				{@const darkness = Math.round(100 * (1 - sfx.tone / 255))}
				{@render slider('Darkness', darkness, [5, 90, 1], `${darkness}%`, (v) => ({
					tone: Math.round(255 * (1 - v / 100))
				}))}
				{#if sfx.dotPitch > 0}
					{@render slider('Dot spacing', sfx.dotPitch, [2, 16, 0.1], `${sfx.dotPitch}px`, (v) => ({
						dotPitch: v
					}))}
				{/if}
			{/if}
			{#if sfx.fill !== 'solid'}
				{@render slider('Outline', sfx.outline, [0.5, 12, 0.1], `${sfx.outline}px`, (v) => ({
					outline: v
				}))}
			{/if}
			{@render slider('White edge', sfx.edge, [0, 12, 0.1], `${sfx.edge}px`, (v) => ({ edge: v }))}
			{@render slider(
				'Roughness',
				sfx.roughness,
				[0, 1, 0.01],
				`${Math.round(100 * sfx.roughness)}%`,
				(v) => ({ roughness: v })
			)}
			{@render choices('Direction', ARRANGEMENTS, sfx.arrange ?? 'auto', (arrange) =>
				choose({ arrange })
			)}
			{@render slider(
				'Size',
				sfx.scale ?? 1,
				[0.4, 2.5, 0.05],
				`${Math.round(100 * (sfx.scale ?? 1))}%`,
				(v) => ({ scale: v })
			)}
			{@render slider(
				'Letter spacing',
				sfx.spacing ?? 0,
				[-0.2, 1.5, 0.05],
				`${Math.round(100 * (sfx.spacing ?? 0))}%`,
				(v) => ({ spacing: v })
			)}
			{@render slider('Tilt', sfx.turn ?? 0, [-180, 180, 1], `${sfx.turn ?? 0}°`, (v) => ({
				turn: v
			}))}
			{@render slider(
				'Curve',
				sfx.curve ?? 0,
				[-1, 1, 0.05],
				`${Math.round(100 * (sfx.curve ?? 0))}%`,
				(v) => ({ curve: v })
			)}
			<Button variant="outline" class="border-primary-border w-full border-2" onclick={usePlainText}>
				Use plain text instead
			</Button>
		{/if}
	</div>
{/if}

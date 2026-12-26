<script lang="ts">
	import ScanText from '@lucide/svelte/icons/scan-text';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
	import { Button, editorState } from '$lib';
	import type { Detection } from '$lib/stores/EditorApi';
	import { Separator } from 'bits-ui';
	import SfxSwitch from '../SfxSwitch.svelte';

	let bubbles = $derived(editorState.activePage?.bubbles || []);
	let totalBubbles = $derived(bubbles.length);
	let isDetected = $derived(editorState.activePage?.detected || false);

	let running = $state<Detection | null>(null);
	/** What the last run on a page did. */
	let note = $state<{ pageId: string; text: string } | null>(null);

	async function run(what: Detection) {
		const page = editorState.activePage;
		if (!page) return;
		const hadSome = page.bubbles.length > 0;
		running = what;
		note = null;
		const added = await editorState.detect(what);
		running = null;
		if (added === null || !hadSome || what === 'reset') return;
		note = {
			pageId: page.pageId,
			text: added
				? `Added ${added} that ${added === 1 ? 'was' : 'were'} missing. The rest is unchanged.`
				: 'Nothing new was found, so nothing changed.'
		};
	}

	function reset() {
		if (
			confirm(
				'Replace everything on this page with a fresh detection? This removes your own shapes and the text and lettering in them. You can undo it.'
			)
		) {
			run('reset');
		}
	}
</script>

<div
	class="border-primary-border ring-accent flex h-auto flex-col gap-5 rounded-lg border-2 bg-surface p-4 ring-1"
>
	<div class="flex flex-col gap-6">
		<div class="ml-1 flex flex-row items-center gap-4">
			<ScanText class="text-accent-ink h-5 w-5" />
			<p class="font-semibold text-ink">Speech Bubble Detection</p>
		</div>

		<div class="flex flex-col gap-3">
			<Button
				class="flex w-full items-center justify-center gap-3 shadow-md"
				onclick={() => run('bubbles')}
				disabled={editorState.isProcessing}
			>
				{#if running === 'bubbles'}
					<Loader2 class="h-4 w-4 animate-spin" />
					Detecting Speech Bubbles...
				{:else}
					Run AI Bubble Detection
				{/if}
			</Button>

			<Button
				variant="outline"
				class="border-accent hover:text-accent-ink flex w-full items-center justify-center gap-3 text-ink shadow-md hover:bg-accent/20"
				onclick={() => run('sfx')}
				disabled={editorState.isProcessing}
			>
				{#if running === 'sfx'}
					<Loader2 class="h-4 w-4 animate-spin" />
					Detecting SFX...
				{:else}
					<Sparkles class="h-4 w-4" />
					Run AI SFX Detection
				{/if}
			</Button>

			{#if note && note.pageId === editorState.activePageId && !running}
				<p role="status" class="px-1 text-sm text-soft">{note.text}</p>
			{:else if totalBubbles > 0}
				<p class="px-1 text-xs text-muted">Only adds what is missing. Your edits stay.</p>
			{/if}

			{#if isDetected}
				<Button
					variant="ghost"
					size="sm"
					class="border-primary-border w-full border"
					title="Removes your edits on this page and detects everything again"
					onclick={reset}
					disabled={editorState.isProcessing}
				>
					{#if running === 'reset'}
						<Loader2 class="animate-spin" />Resetting...
					{:else}
						<RotateCcw />Reset to AI Detection
					{/if}
				</Button>
			{/if}
		</div>

		<Separator.Root orientation="horizontal" class="h-[2px] w-full shrink-0 bg-control" />

		<div class="flex flex-col gap-3 px-1 text-sm">
			<div class="flex justify-between">
				<span class="font-medium text-muted">Detection Status:</span>
				<span class={`font-semibold ${isDetected ? 'text-ok' : 'text-warn'}`}>
					{isDetected ? 'Detected' : 'Not Run Yet'}
				</span>
			</div>
			<div class="flex justify-between">
				<span class="font-medium text-muted">Total Bubbles:</span>
				<span class="font-semibold text-ink">{totalBubbles}</span>
			</div>
			{#if bubbles.some((b) => b.id === editorState.activeBubbleId)}
				<div class="flex justify-between">
					<span class="font-medium text-muted">Selected:</span>
					<SfxSwitch />
				</div>
			{/if}
		</div>
	</div>
</div>

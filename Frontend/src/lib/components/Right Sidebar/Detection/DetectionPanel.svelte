<script lang="ts">
	import ScanText from '@lucide/svelte/icons/scan-text';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Hand from '@lucide/svelte/icons/hand';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Plus from '@lucide/svelte/icons/plus';
	import { Button, editorState } from '$lib';
	import { Separator } from 'bits-ui';
	import SfxSwitch from '../SfxSwitch.svelte';

	let bubbles = $derived(editorState.activePage?.bubbles || []);
	let totalBubbles = $derived(bubbles.length);
	let isDetected = $derived(editorState.activePage?.detected || false);

	let detectionType = $state<'bubble' | 'sfx' | null>(null);

	async function handleDetectClick() {
		detectionType = 'bubble';
		try {
			await editorState.detectBubbles();
		} finally {
			detectionType = null;
		}
	}

	async function handleDetectSFXClick() {
		detectionType = 'sfx';
		try {
			await editorState.detectSFX();
		} finally {
			detectionType = null;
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
				onclick={handleDetectClick}
				disabled={editorState.isProcessing}
			>
				{#if editorState.isProcessing && detectionType === 'bubble'}
					<Loader2 class="h-4 w-4 animate-spin" />
					Detecting Speech Bubbles...
				{:else}
					Run AI Bubble Detection
				{/if}
			</Button>

			<Button
				variant="outline"
				class="border-accent hover:text-accent-ink flex w-full items-center justify-center gap-3 text-ink shadow-md hover:bg-accent/20"
				onclick={handleDetectSFXClick}
				disabled={editorState.isProcessing}
			>
				{#if editorState.isProcessing && detectionType === 'sfx'}
					<Loader2 class="h-4 w-4 animate-spin" />
					Detecting SFX...
				{:else}
					<Sparkles class="h-4 w-4" />
					Run AI SFX Detection
				{/if}
			</Button>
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

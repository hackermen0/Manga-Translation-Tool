<script lang="ts">
	import type { Snippet } from 'svelte';
	import Button from './Button.svelte';

	interface Props {
		/** When the wait began, in milliseconds. */
		since: number;
		halfPrice: boolean;
		onend: (how: 'stop' | 'full-price') => Promise<void>;
		/** What it is for, if that is not clear. */
		children?: Snippet;
	}

	let { since, halfPrice, onend, children }: Props = $props();

	let ending = $state(false);
	let now = $state(Date.now());

	$effect(() => {
		now = Date.now();
		const timer = setInterval(() => (now = Date.now()), 1000);
		return () => clearInterval(timer);
	});

	let clock = $derived.by(() => {
		const seconds = Math.max(0, Math.floor((now - since) / 1000));
		return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
	});

	async function end(how: 'stop' | 'full-price') {
		ending = true;
		await onend(how);
		ending = false;
	}
</script>

<div class="border-line-soft bg-sunken text-ink flex flex-col gap-3 rounded-lg border p-3 text-sm">
	<div class="flex justify-between gap-3">
		<p role="status">
			{halfPrice ? "Waiting for Google's half-price queue" : 'Waiting for Gemini'}
			{@render children?.()}
		</p>
		<p class="tabular-nums">{clock}</p>
	</div>
	<div class="flex gap-2">
		{#if halfPrice}
			<Button
				size="sm"
				class="flex-1"
				type="button"
				disabled={ending}
				onclick={() => end('full-price')}
			>
				Get it at full price
			</Button>
		{/if}
		<Button
			size="sm"
			variant="outline"
			type="button"
			class={halfPrice ? '' : 'flex-1'}
			disabled={ending}
			onclick={() => end('stop')}
		>
			Stop
		</Button>
	</div>
	{#if halfPrice}
		<p class="text-muted text-xs">
			This can take up to 15 minutes. If you end it, Google may still charge for the half-price
			request.
		</p>
	{/if}
</div>

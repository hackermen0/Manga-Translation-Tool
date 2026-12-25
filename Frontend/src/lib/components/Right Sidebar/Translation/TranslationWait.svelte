<script lang="ts">
	import { Button, editorState } from '$lib';

	let wait = $derived(editorState.translationWait);
	let ending = $state(false);
	let now = $state(Date.now());

	$effect(() => {
		if (!wait) return;
		now = Date.now();
		const timer = setInterval(() => (now = Date.now()), 1000);
		return () => clearInterval(timer);
	});

	let clock = $derived.by(() => {
		const seconds = Math.max(0, Math.floor((now - (wait?.since ?? now)) / 1000));
		return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
	});

	async function end(how: 'stop' | 'full-price') {
		ending = true;
		await editorState.endTranslationWait(how);
		ending = false;
	}
</script>

{#if wait}
	<div
		class="border-line-soft bg-sunken text-ink flex flex-col gap-3 rounded-lg border p-3 text-sm"
	>
		<div class="flex justify-between gap-3">
			<p role="status">
				{wait.halfPrice ? "Waiting for Google's half-price queue" : 'Waiting for Gemini'}
				{#if wait.page.pageId !== editorState.activePageId}
					<span class="text-muted block">For another page: {wait.page.originalFilename}</span>
				{/if}
			</p>
			<p class="tabular-nums">{clock}</p>
		</div>
		<div class="flex gap-2">
			{#if wait.halfPrice}
				<Button size="sm" class="flex-1" disabled={ending} onclick={() => end('full-price')}>
					Get it at full price
				</Button>
			{/if}
			<Button
				size="sm"
				variant="outline"
				class={wait.halfPrice ? '' : 'flex-1'}
				disabled={ending}
				onclick={() => end('stop')}
			>
				Stop
			</Button>
		</div>
		{#if wait.halfPrice}
			<p class="text-muted text-xs">
				This can take up to 15 minutes. If you end it, Google may still charge for the half-price
				request.
			</p>
		{/if}
	</div>
{/if}

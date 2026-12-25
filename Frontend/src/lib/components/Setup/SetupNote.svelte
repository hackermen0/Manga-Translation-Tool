<script lang="ts">
	import { modelSetup } from '$lib/stores/ModelSetup.svelte';

	const failed = $derived(modelSetup.status?.state === 'failed');
</script>

<!-- Below the top bar. The drawing tools are at the bottom of the page. -->
<div
	role={failed ? 'alert' : undefined}
	class="border-primary-border bg-background-light fixed top-16 left-1/2 z-40 flex -translate-x-1/2 items-center gap-3 rounded-md border-2 px-4 py-2.5 text-sm shadow-lg"
>
	{#if failed}
		<span class="max-w-md">
			<span class="font-semibold">The model download stopped.</span>
			{modelSetup.status?.problem}
		</span>
		<button
			class="bg-primary text-primary-foreground focus-visible:ring-primary shrink-0 cursor-pointer rounded-md px-3 py-1.5 font-medium focus-visible:ring-2 focus-visible:ring-offset-2 ring-offset-surface focus-visible:outline-none"
			onclick={() => modelSetup.tryAgain()}
		>
			Try again
		</button>
	{:else}
		<span class="whitespace-nowrap">Downloading models</span>
		<span class="h-2 w-28 overflow-hidden rounded-full bg-control-strong" aria-hidden="true">
			<span
				class="bg-primary block h-full rounded-full transition-[width] duration-700 ease-out motion-reduce:transition-none"
				style:width="{modelSetup.percent}%"
			></span>
		</span>
		<span class="w-9 text-right tabular-nums">{modelSetup.percent}%</span>
	{/if}
</div>

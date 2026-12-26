<script lang="ts">
	import type { Snippet } from 'svelte';
	import { onMount } from 'svelte';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import { BACKEND_URL } from '$lib/config';
	import { apiListSeries, type SeriesMetadata } from '$lib/stores/EditorApi';
	import Settings from '$lib/components/Bottombar/Settings/Settings.svelte';

	interface Props {
		/** Everything saved, or null while it loads. */
		series: SeriesMetadata[] | null;
		/** Uses the whole window instead of a column in the middle. */
		isWide?: boolean;
		children: Snippet;
	}

	let { series = $bindable(), isWide = false, children }: Props = $props();

	const RETRY_MS = 2000;
	// The desktop app opens alongside the server, which needs a while to load its models
	const ATTEMPTS_BEFORE_WARNING = 10;
	let failedAttempts = $state(0);

	onMount(() => {
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;

		async function load() {
			try {
				series = await apiListSeries();
			} catch {
				failedAttempts++;
				if (!stopped) timer = setTimeout(load, RETRY_MS);
			}
		}

		load();
		return () => {
			stopped = true;
			clearTimeout(timer);
		};
	});
</script>

<div class="bg-secondary flex h-screen w-screen flex-col overflow-hidden border-2">
	<header
		class="border-primary-border bg-background-light flex h-[54px] flex-none items-center border-b-2 px-6"
	>
		<a href="/" class="text-primary text-base font-semibold">Bubblewright</a>
	</header>

	<main class="bg-well flex-1 overflow-y-auto shadow-inner">
		{#if series === null}
			<div
				role="status"
				class="text-soft flex h-full flex-col items-center justify-center gap-3 px-6 text-center text-sm"
			>
				<Loader2 class="text-primary h-6 w-6 animate-spin" />
				{#if failedAttempts < ATTEMPTS_BEFORE_WARNING}
					<p>
						{failedAttempts === 0 ? 'Loading your series...' : 'Waiting for the server to start...'}
					</p>
				{:else}
					<p class="text-primary font-semibold">No response from the server at {BACKEND_URL}</p>
					<p>Check that the backend is running. This screen will connect as soon as it is.</p>
				{/if}
			</div>
		{:else}
			<div class={isWide ? 'flex min-h-full flex-col px-6 py-5' : 'mx-auto max-w-6xl px-6 py-8'}>
				{@render children()}
			</div>
		{/if}
	</main>

	<footer
		class="border-primary-border bg-background-light flex h-[4rem] flex-none items-center border-t-2 px-4"
	>
		<Settings />
	</footer>
</div>

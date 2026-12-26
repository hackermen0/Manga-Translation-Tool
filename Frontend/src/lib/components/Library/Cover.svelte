<script lang="ts">
	import ImageOff from '@lucide/svelte/icons/image-off';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import { BACKEND_URL } from '$lib/config';

	interface Props {
		title: string;
		image: string | null;
		/** The two notes under the title. */
		left: string;
		right: string;
		isOpening?: boolean;
		disabled?: boolean;
		onclick: () => void;
	}

	let { title, image, left, right, isOpening = false, disabled = false, onclick }: Props = $props();
</script>

<button
	class="group flex w-full min-w-0 cursor-pointer flex-col rounded-md text-left focus:outline-none"
	onclick={onclick}
	disabled={disabled}
	title={title}
>
	<span
		class="group-hover:ring-accent group-focus-visible:ring-primary bg-surface ring-line-strong relative flex aspect-[5/7] w-full items-center justify-center overflow-hidden rounded-md ring-1 transition-shadow group-hover:shadow-lg group-hover:ring-4 group-focus-visible:ring-4"
	>
		{#if image}
			<img
				src={`${BACKEND_URL}${image}`}
				alt=""
				loading="lazy"
				class="h-full w-full object-cover object-top"
			/>
		{:else}
			<ImageOff class="text-faint h-7 w-7" />
		{/if}
		{#if isOpening}
			<span class="bg-surface/70 absolute inset-0 flex items-center justify-center">
				<Loader2 class="text-primary h-6 w-6 animate-spin" />
			</span>
		{/if}
	</span>
	<span class="text-primary mt-3 w-full truncate text-sm font-semibold">{title}</span>
	<span class="text-soft mt-0.5 flex w-full justify-between gap-2 text-xs">
		<span class="truncate">{left}</span>
		<span class="shrink-0">{right}</span>
	</span>
</button>

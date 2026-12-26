<script lang="ts">
	import type { Component, Snippet } from 'svelte';
	import type { IconProps } from '@lucide/svelte';
	import { Button } from '$lib';

	interface Props {
		/** Shown in the corner of the cover when the pointer or the keyboard is on it. */
		actions: { title: string; icon: Component<IconProps, {}, ''>; onclick: () => void }[];
		children: Snippet;
	}

	let { actions, children }: Props = $props();
</script>

<div class="group/cover relative min-w-0">
	{@render children()}
	<div
		class="absolute top-2 right-2 flex gap-1 opacity-0 group-focus-within/cover:opacity-100 group-hover/cover:opacity-100 [@media(hover:none)]:opacity-100"
	>
		{#each actions as { title, icon, onclick } (title)}
			<Button
				variant="ghost"
				size="icon"
				class="bg-surface text-ink hover:bg-accent h-8 w-8 shadow"
				title={title}
				icon={icon}
				onclick={onclick}
			/>
		{/each}
	</div>
</div>

<script lang="ts">
	import User from '@lucide/svelte/icons/user';
	import { faceUrl } from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';
	import type { Character } from '$lib/series/story';

	let { character, class: className = '' }: { character: Character; class?: string } = $props();

	let letter = $derived((character.en || character.ja).trim().charAt(0).toUpperCase());
</script>

<span
	class="bg-well text-soft flex items-center justify-center overflow-hidden rounded-full font-semibold {className}"
>
	{#if character.face && seriesState.id}
		<img
			src={faceUrl(seriesState.id, character.face)}
			alt=""
			draggable="false"
			class="h-full w-full object-cover"
		/>
	{:else if letter}
		{letter}
	{:else}
		<User class="h-1/2 w-1/2" />
	{/if}
</span>

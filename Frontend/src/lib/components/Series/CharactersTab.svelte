<script lang="ts">
	import UserPlus from '@lucide/svelte/icons/user-plus';
	import { Button } from '$lib';
	import { addCharacter, type Story } from '$lib/series/story';
	import type { ChapterMetadata } from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';
	import CharacterMap, { type Selection } from './CharacterMap.svelte';
	import CharacterSheet from './CharacterSheet.svelte';
	import RelationshipSheet from './RelationshipSheet.svelte';

	interface Props {
		story: Story;
		chapters: ChapterMetadata[];
		onrenamed: (before: string, after: string) => void;
	}

	let { story, chapters, onrenamed }: Props = $props();

	let selected = $state<Selection>(null);
	let map = $state<CharacterMap | null>(null);
	let added = 0;

	// Undo can take away what is chosen, so these are looked up each time
	let character = $derived(
		selected?.kind === 'character' && story.characters.find((c) => c.id === selected!.id)
	);
	let relationship = $derived(
		selected?.kind === 'relationship' && story.relationships.find((r) => r.id === selected!.id)
	);

	/** Shows everyone, for when several were added at once. */
	export function showAll() {
		map?.fit();
	}

	function add() {
		const id = seriesState.edit(`add ${++added}`, (s) => addCharacter(s).id);
		if (!id) return;
		selected = { kind: 'character', id };
		map?.show(id);
	}
</script>

<div class="relative min-h-[460px] flex-1">
	<div class="absolute inset-y-0 right-[392px] left-0">
		<CharacterMap bind:this={map} story={story} bind:selected={selected} />
		{#if story.characters.length === 0}
			<div
				class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center"
			>
				<p class="text-ink font-semibold">Who is in this story?</p>
				<p class="text-soft max-w-sm text-sm">
					Add the main characters with a face from the manga, then connect them to show how they are
					related. Or let Gemini suggest them with "Fill in from a chapter".
				</p>
				<Button class="pointer-events-auto" icon={UserPlus} onclick={add}>Add a character</Button>
			</div>
		{:else}
			<Button size="sm" class="absolute top-3 left-3 shadow-sm" icon={UserPlus} onclick={add}>
				Add character
			</Button>
		{/if}
	</div>

	<aside
		class="border-line bg-surface absolute inset-y-0 right-0 w-[376px] overflow-y-auto rounded-lg border p-5"
	>
		{#if character}
			{#key character.id}
				<CharacterSheet
					story={story}
					character={character}
					chapters={chapters}
					bind:selected={selected}
					onrenamed={onrenamed}
				/>
			{/key}
		{:else if relationship}
			{#key relationship.id}
				<RelationshipSheet story={story} relationship={relationship} bind:selected={selected} />
			{/key}
		{:else}
			<p class="text-strong text-sm font-semibold">Choose a character or a line to edit it.</p>
			<ul class="text-soft mt-3 list-disc space-y-2 pl-5 text-sm">
				<li>Drag a face to move it.</li>
				<li>Drag the link button on a face to another character to connect them.</li>
				<li>Drag the background to look around, and scroll to zoom.</li>
			</ul>
		{/if}
	</aside>
</div>

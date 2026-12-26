<script lang="ts">
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { Button } from '$lib';
	import { nameOf, type Relationship, type Story } from '$lib/series/story';
	import { decline, relationshipKey } from '$lib/series/suggestions';
	import { seriesState } from '$lib/stores/Series.svelte';
	import type { Selection } from './CharacterMap.svelte';
	import Face from './Face.svelte';
	import Field from './Field.svelte';

	interface Props {
		story: Story;
		relationship: Relationship;
		selected: Selection;
	}

	let { story, relationship, selected = $bindable() }: Props = $props();

	let a = $derived(story.characters.find((c) => c.id === relationship.a));
	let b = $derived(story.characters.find((c) => c.id === relationship.b));

	function remove() {
		// Looked up first: without a selection there is no relationship here any more
		const { id } = relationship;
		const key = a && b && relationshipKey(a, b);
		selected = null;
		seriesState.edit(`remove ${id}`, (s) => {
			if (key) decline(s, key);
			s.relationships = s.relationships.filter((r) => r.id !== id);
		});
	}
</script>

{#if a && b}
	<div class="flex items-start gap-2">
		<div class="flex min-w-0 flex-1 items-center gap-3">
			{#each [a, b] as character (character.id)}
				<button
					class="focus-visible:ring-primary flex w-24 min-w-0 cursor-pointer flex-col items-center gap-1 rounded-lg focus-visible:ring-2 focus-visible:outline-none"
					title={`Open ${nameOf(character)}`}
					onclick={() => (selected = { kind: 'character', id: character.id })}
				>
					<Face character={character} class="ring-line-strong h-16 w-16 text-xl ring-1" />
					<span class="text-ink w-full truncate text-center text-sm font-semibold">
						{nameOf(character)}
					</span>
				</button>
			{/each}
		</div>
		<Button
			variant="ghost"
			size="icon"
			class="h-8 w-8 shrink-0"
			title="Delete relationship"
			icon={Trash2}
			onclick={remove}
		/>
	</div>

	<div class="mt-5 flex flex-col gap-3">
		<Field
			label="How are they related?"
			of={relationship}
			name="label"
			placeholder="Exes; she is a year above him"
		/>
		<Field
			label={`${nameOf(a)} calls ${nameOf(b)}`}
			of={relationship}
			name="a_calls_b"
			placeholder="Rin-senpai"
		/>
		<Field
			label={`${nameOf(b)} calls ${nameOf(a)}`}
			of={relationship}
			name="b_calls_a"
			placeholder="Kei-kun"
		/>
	</div>
{/if}

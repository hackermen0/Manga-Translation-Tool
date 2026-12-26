<script lang="ts">
	import ImageIcon from '@lucide/svelte/icons/image';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { Button } from '$lib';
	import { field } from '$lib/components/Library/field';
	import {
		mergeCharacters,
		nameOf,
		relate,
		removeCharacter,
		type Character,
		type Story
	} from '$lib/series/story';
	import { characterKey, decline } from '$lib/series/suggestions';
	import type { ChapterMetadata } from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';
	import type { Selection } from './CharacterMap.svelte';
	import Face from './Face.svelte';
	import FacePicker from './FacePicker.svelte';
	import Field from './Field.svelte';

	interface Props {
		story: Story;
		character: Character;
		chapters: ChapterMetadata[];
		selected: Selection;
		onrenamed: (before: string, after: string) => void;
	}

	let { story, character, chapters, selected = $bindable(), onrenamed }: Props = $props();

	let isPicking = $state(false);

	let others = $derived(story.characters.filter((c) => c.id !== character.id));
	let relations = $derived(
		story.relationships
			.filter((r) => r.a === character.id || r.b === character.id)
			.map((r) => ({
				...r,
				other: story.characters.find((c) => c.id === (r.a === character.id ? r.b : r.a))
			}))
	);
	let strangers = $derived(others.filter((c) => !relations.some((r) => r.other?.id === c.id)));

	function connect(other: string) {
		const line = seriesState.edit(`relate ${character.id} ${other}`, (s) =>
			relate(s, character.id, other)
		);
		if (line) selected = { kind: 'relationship', id: line.id };
	}

	function merge(gone: string) {
		seriesState.edit(`merge ${gone}`, (s) => mergeCharacters(s, character.id, gone));
	}

	function remove() {
		// Looked up first: without a selection there is no character here any more
		const { id } = character;
		const key = characterKey(character);
		selected = null;
		seriesState.edit(`remove ${id}`, (s) => {
			decline(s, key);
			removeCharacter(s, id);
		});
	}

	/** A menu that does something and then shows its first line again. */
	function pick(e: Event & { currentTarget: HTMLSelectElement }, then: (id: string) => void) {
		const id = e.currentTarget.value;
		e.currentTarget.value = '';
		if (id) then(id);
	}
</script>

<div class="flex items-center gap-4">
	<button
		class="group focus-visible:ring-primary relative shrink-0 cursor-pointer rounded-full focus-visible:ring-4 focus-visible:outline-none disabled:cursor-default"
		title={chapters.length ? 'Choose a face from a page' : 'Add a chapter first to choose a face'}
		disabled={chapters.length === 0}
		onclick={() => (isPicking = true)}
	>
		<Face character={character} class="ring-line-strong h-20 w-20 text-2xl ring-1" />
		<span
			class="bg-primary text-primary-foreground absolute right-0 bottom-0 flex h-7 w-7 items-center justify-center rounded-full shadow group-disabled:hidden"
		>
			<ImageIcon class="h-3.5 w-3.5" />
		</span>
	</button>
	<h3 class="text-ink min-w-0 flex-1 text-lg font-bold break-words">{nameOf(character)}</h3>
	<Button
		variant="ghost"
		size="icon"
		class="h-8 w-8 shrink-0 self-start"
		title="Delete character"
		icon={Trash2}
		onclick={remove}
	/>
</div>

<div class="mt-5 grid grid-cols-2 gap-3">
	<Field label="Name in English" of={character} name="en" onchanged={onrenamed} />
	<Field label="In the original" of={character} name="ja" />
	<Field
		label="Pronouns"
		of={character}
		name="pronouns"
		suggestions={['she/her', 'he/him', 'they/them']}
	/>
	<Field label="Role" of={character} name="role" placeholder="Lead, his boss..." />
</div>
<div class="mt-3 flex flex-col gap-3">
	<Field
		label="Way of speaking"
		of={character}
		name="voice"
		placeholder="Teasing, polite, uses slang..."
	/>
	<Field label="Looks" of={character} name="looks" placeholder="Glasses, long dark hair..." />
	<Field label="Notes" of={character} name="notes" rows={3} />
</div>

<h4 class="text-strong mt-5 text-sm font-semibold">Relationships</h4>
<ul class="mt-2 flex flex-col gap-1">
	{#each relations as { id, label, other } (id)}
		<li>
			<button
				class="hover:bg-sunken focus-visible:ring-primary flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 text-left text-sm focus-visible:ring-2 focus-visible:outline-none"
				onclick={() => (selected = { kind: 'relationship', id })}
			>
				{#if other}<Face character={other} class="h-8 w-8 shrink-0 text-xs" />{/if}
				<span class="min-w-0">
					<span class="text-ink block truncate font-medium">{nameOf(other)}</span>
					<span class="text-soft block truncate text-xs">{label || 'How are they related?'}</span>
				</span>
			</button>
		</li>
	{/each}
</ul>
{#if strangers.length}
	<select
		class="{field} mt-2 text-sm"
		aria-label="Add a relationship"
		onchange={(e) => pick(e, connect)}
	>
		<option value="">Add a relationship to...</option>
		{#each strangers as other (other.id)}
			<option value={other.id}>{nameOf(other)}</option>
		{/each}
	</select>
{:else if others.length === 0}
	<p class="text-muted text-xs">Add another character to connect them.</p>
{/if}

{#if others.length}
	<h4 class="text-strong mt-5 text-sm font-semibold">Added twice?</h4>
	<select class="{field} mt-2 text-sm" aria-label="Merge with" onchange={(e) => pick(e, merge)}>
		<option value="">Same person as...</option>
		{#each others as other (other.id)}
			<option value={other.id}>{nameOf(other)}</option>
		{/each}
	</select>
	<p class="text-muted mt-1 text-xs">
		Joins both into this one. What is filled in here stays, and only gaps are filled.
	</p>
{/if}

{#if isPicking}
	<FacePicker character={character} chapters={chapters} onclose={() => (isPicking = false)} />
{/if}

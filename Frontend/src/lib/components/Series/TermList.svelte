<script lang="ts">
	import { tick } from 'svelte';
	import Plus from '@lucide/svelte/icons/plus';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { Button } from '$lib';
	import { field } from '$lib/components/Library/field';
	import type { Term } from '$lib/series/story';
	import { decline, termKey } from '$lib/series/suggestions';
	import { seriesState } from '$lib/stores/Series.svelte';

	interface Props {
		title: string;
		about: string;
		/** What one of them is called. */
		one: string;
		list: 'terms' | 'jokes';
		terms: Term[];
		/** An example for each column. */
		examples: Term;
		onrenamed?: (before: string, after: string) => void;
	}

	let { title, about, one, list, terms, examples, onrenamed }: Props = $props();

	const COLUMNS = [
		['source', 'Original'],
		['target', 'English'],
		['note', 'Note']
	] as const;

	let rows = $state<HTMLDivElement | null>(null);
	let steps = 0;
	let before = '';

	async function add() {
		seriesState.edit(`add ${list} ${++steps}`, (s) => {
			s[list].push({ source: '', target: '', note: '' });
		});
		await tick();
		rows?.querySelector<HTMLInputElement>('[data-row]:last-of-type input')?.focus();
	}
</script>

<section>
	<h3 class="text-ink font-semibold">{title}</h3>
	<p class="text-soft mt-1 max-w-2xl text-sm">{about}</p>
	{#if terms.length}
		<div bind:this={rows} class="mt-4 flex flex-col gap-2">
			<div
				class="text-strong grid grid-cols-[1fr_1fr_1.5fr_2rem] gap-2 text-sm font-semibold"
				aria-hidden="true"
			>
				{#each COLUMNS as [key, label] (key)}<span>{label}</span>{/each}
			</div>
			{#each terms as term, i (i)}
				<div data-row class="grid grid-cols-[1fr_1fr_1.5fr_2rem] items-center gap-2">
					{#each COLUMNS as [key, label] (key)}
						<input
							type="text"
							aria-label={`${label}, ${one} ${i + 1}`}
							maxlength="300"
							class="{field} py-2 text-sm"
							placeholder={i === 0 ? examples[key] : ''}
							value={term[key]}
							onfocus={() => (before = term[key])}
							oninput={(e) => {
								const text = e.currentTarget.value;
								seriesState.edit(`${list} ${i} ${key}`, () => (term[key] = text));
							}}
							onchange={() => {
								if (key === 'target') onrenamed?.(before, term[key]);
								before = term[key];
							}}
							onkeydown={(e) => {
								if (e.key === 'Enter' && i === terms.length - 1) add();
							}}
						/>
					{/each}
					<Button
						variant="ghost"
						size="icon"
						class="h-8 w-8"
						title={`Delete ${term.target || term.source || `${one} ${i + 1}`}`}
						icon={Trash2}
						onclick={() =>
							seriesState.edit(`remove ${++steps}`, (s) => {
								if (term.source.trim())
									decline(s, termKey(list === 'terms' ? 'term' : 'joke', term.source));
								s[list].splice(i, 1);
							})}
					/>
				</div>
			{/each}
		</div>
	{/if}
	<Button variant="outline" size="sm" class="mt-4" icon={Plus} onclick={add}>Add {one}</Button>
</section>

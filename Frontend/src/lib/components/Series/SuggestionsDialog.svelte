<script lang="ts">
	import { SvelteSet } from 'svelte/reactivity';
	import Modal from '$lib/components/Library/Modal.svelte';
	import { listSuggestions, acceptSuggestions, type Suggestion } from '$lib/series/suggestions';
	import type { Story } from '$lib/series/story';
	import {
		apiForgetSuggestions,
		apiUpdateChapter,
		type ChapterMetadata,
		type WaitingSuggestions
	} from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';

	interface Props {
		story: Story;
		waiting: WaitingSuggestions;
		chapter?: ChapterMetadata;
		onclose: () => void;
		ondone: () => Promise<void>;
	}

	let { story, waiting, chapter, onclose, ondone }: Props = $props();

	const SUMMARY = 'summary';
	const GROUPS = [
		['character', 'Characters'],
		['relationship', 'Relationships'],
		['term', 'Terms'],
		['joke', 'Running jokes'],
		['notes', 'Story']
	] as const;

	// Looked up once: what is offered must not change while the user is choosing
	// svelte-ignore state_referenced_locally
	const offered = listSuggestions(story, waiting.story);
	// svelte-ignore state_referenced_locally
	const hasSummary = Boolean(waiting.summary && chapter && !chapter.summary.trim());
	const chosen = new SvelteSet([...offered.map((s) => s.key), ...(hasSummary ? [SUMMARY] : [])]);

	const canHave = (s: Suggestion) => s.needs.every((key) => chosen.has(key));
	let total = $derived(
		offered.filter((s) => chosen.has(s.key) && canHave(s)).length +
			(hasSummary && chosen.has(SUMMARY) ? 1 : 0)
	);

	const offeredCount = offered.length + (hasSummary ? 1 : 0);
	let action = $derived.by(() => {
		if (offeredCount === 0) return 'OK';
		if (total === 0) return 'Skip all';
		return total === offeredCount ? `Add all ${total}` : `Add ${total} and skip the rest`;
	});

	function toggle(key: string) {
		if (!chosen.delete(key)) chosen.add(key);
	}

	async function add() {
		if (hasSummary && chosen.has(SUMMARY)) {
			await apiUpdateChapter(waiting.workspace_id, { summary: waiting.summary });
			chapter!.summary = waiting.summary;
		}
		seriesState.edit(`suggestions ${Date.now()}`, (s) =>
			acceptSuggestions(s, waiting.story, new Set(chosen))
		);
		await seriesState.flush();
		if (seriesState.saving !== 'saved') throw new Error('The series could not be saved.');
		await apiForgetSuggestions(seriesState.id!, waiting.workspace_id);
		await ondone();
	}
</script>

{#snippet row(key: string, title: string, details: string[], isMore = false, isPossible = true)}
	<label
		class="hover:bg-sunken flex cursor-pointer items-start gap-3 rounded-lg px-2 py-1.5 {isPossible
			? ''
			: 'opacity-50'}"
	>
		<input
			type="checkbox"
			class="accent-primary mt-0.5 h-4 w-4 shrink-0"
			checked={chosen.has(key) && isPossible}
			disabled={!isPossible}
			onchange={() => toggle(key)}
		/>
		<span class="min-w-0">
			<span class="text-ink font-medium">{title}</span>
			{#if isMore}<span class="text-muted">, adds to what you have</span>{/if}
			{#each details as detail (detail)}
				<span class="text-soft block">{detail}</span>
			{/each}
		</span>
	</label>
{/snippet}

<Modal
	title={`Suggestions from ${waiting.chapter}`}
	action={action}
	cancel="Later"
	isWide
	onaction={add}
	onclose={onclose}
>
	{#if offered.length || hasSummary}
		<p class="text-soft text-sm">
			Untick what is wrong. You can change everything afterwards, and what you wrote yourself is
			never replaced.
		</p>
		<div class="mt-4 max-h-[58vh] space-y-5 overflow-y-auto text-sm">
			{#each GROUPS as [kind, title] (kind)}
				{@const group = offered.filter((s) => s.kind === kind)}
				{#if group.length || (kind === 'notes' && hasSummary)}
					<section>
						<h4 class="text-strong mb-1 px-2 font-semibold">{title}</h4>
						{#each group as s (s.key)}
							{@render row(s.key, s.title, s.details, s.isMore, canHave(s))}
						{/each}
						{#if kind === 'notes' && hasSummary}
							{@render row(SUMMARY, `Summary of ${waiting.chapter}`, [waiting.summary])}
						{/if}
					</section>
				{/if}
			{/each}
		</div>
	{:else}
		<p class="text-soft text-sm">There is nothing new in them.</p>
	{/if}
</Modal>

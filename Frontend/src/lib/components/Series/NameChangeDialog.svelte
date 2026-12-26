<script lang="ts">
	import { count } from '$lib/components/Library/editedAgo';
	import Modal from '$lib/components/Library/Modal.svelte';
	import type { TextChange } from '$lib/stores/EditorApi';

	interface Props {
		before: string;
		after: string;
		changes: TextChange[];
		onclose: () => void;
		onagreed: () => Promise<void>;
	}

	let { before, after, changes, onclose, onagreed }: Props = $props();
</script>

<Modal
	title={`Change "${before}" to "${after}" on your pages too?`}
	action={`Change ${count(changes.length, 'text')}`}
	isWide
	onaction={onagreed}
	onclose={onclose}
>
	<p class="text-soft text-sm">
		It is in {count(changes.length, 'translated text')}. This is free and can be undone.
	</p>
	<ul
		class="border-line divide-line mt-4 max-h-[45vh] divide-y overflow-y-auto rounded-lg border text-sm"
	>
		{#each changes as change (`${change.workspace_id} ${change.page_id} ${change.bubble_id}`)}
			<li class="flex gap-4 px-3 py-2">
				<span class="text-muted w-32 shrink-0 truncate" title={change.chapter}>
					{change.chapter}, page {change.page_id}
				</span>
				<span class="min-w-0">
					<span class="text-muted block line-through">{change.before}</span>
					<span class="text-ink block">{change.after}</span>
				</span>
			</li>
		{/each}
	</ul>
</Modal>

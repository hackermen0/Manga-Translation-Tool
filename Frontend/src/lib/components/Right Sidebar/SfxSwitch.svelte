<script lang="ts">
	import { editorState } from '$lib';

	let bubble = $derived(
		editorState.activePage?.bubbles.find((b) => b.id === editorState.activeBubbleId)
	);
</script>

{#if bubble}
	<label class="flex cursor-pointer items-center gap-2 text-xs text-gray-500 select-none">
		<input
			type="checkbox"
			checked={bubble.is_sfx ?? false}
			onchange={(e) => editorState.markAsSfx(bubble.id, e.currentTarget.checked)}
			class="accent-accent h-4 w-4 rounded"
		/>
		Treat as sound effect
	</label>
{/if}

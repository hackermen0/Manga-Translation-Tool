<script lang="ts">
	import { editorState } from '$lib';
	import GeminiWait from '$lib/components/ui/GeminiWait.svelte';

	let wait = $derived(editorState.translationWait);
</script>

{#if wait}
	<GeminiWait
		since={wait.since}
		halfPrice={wait.halfPrice}
		onend={(how) => editorState.endTranslationWait(how)}
	>
		{#if wait.page.pageId !== editorState.activePageId}
			<span class="text-muted block">For another page: {wait.page.originalFilename}</span>
		{/if}
	</GeminiWait>
{/if}

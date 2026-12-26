<script lang="ts">
	import { editorState } from '$lib/stores/Editor.svelte';
	import { apiCreateWorkspace, type SeriesMetadata } from '$lib/stores/EditorApi';
	import { nextChapterName } from './chapterName';
	import { count } from './editedAgo';
	import { field } from './field';
	import { focusAll } from './focusAll';
	import Modal from './Modal.svelte';

	interface Props {
		/** The pages of the new chapter. */
		files: File[];
		/** The series it goes in. */
		into: SeriesMetadata;
		onclose: () => void;
		/** Called once the chapter exists and is loaded into the editor state. */
		oncreated?: () => void;
	}

	let { files, into, onclose, oncreated }: Props = $props();

	// The window is made anew for each set of pages
	// svelte-ignore state_referenced_locally
	let name = $state(nextChapterName(into.chapters.map((c) => c.name)));

	async function create() {
		editorState.initWorkspace(await apiCreateWorkspace(name.trim(), files, into.series_id));
		oncreated?.();
		onclose();
	}
</script>

<Modal
	title={`Add a chapter to ${into.name}`}
	action="Create"
	isReady={Boolean(name.trim())}
	onaction={create}
	onclose={onclose}
>
	<p class="text-muted mb-4 text-sm">With the {count(files.length, 'page')} you selected.</p>
	<label class="block text-sm">
		<span class="text-strong mb-1 block font-semibold">Chapter</span>
		<input type="text" bind:value={name} class={field} use:focusAll />
	</label>
</Modal>

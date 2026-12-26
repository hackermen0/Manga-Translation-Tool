<script lang="ts">
	import { editorState } from '$lib/stores/Editor.svelte';
	import { apiDeleteChapter, type ChapterMetadata } from '$lib/stores/EditorApi';
	import { count } from './editedAgo';
	import Modal from './Modal.svelte';

	interface Props {
		chapter: ChapterMetadata;
		onclose: () => void;
		ondeleted: () => Promise<void>;
	}

	let { chapter, onclose, ondeleted }: Props = $props();

	async function remove() {
		await apiDeleteChapter(chapter.workspace_id);
		editorState.forgetChapters([chapter.workspace_id]);
		await ondeleted();
	}
</script>

<Modal
	title={`Delete "${chapter.name}"?`}
	action="Delete chapter"
	isDangerous
	onaction={remove}
	onclose={onclose}
>
	<p class="text-strong text-sm">
		This deletes its {count(chapter.pages_count, 'page')} from Bubblewright, and all translations, lettering
		and redrawing on them. The series keeps its characters, terms and notes.
	</p>
	<p class="text-danger mt-3 text-sm font-semibold">This cannot be undone.</p>
</Modal>

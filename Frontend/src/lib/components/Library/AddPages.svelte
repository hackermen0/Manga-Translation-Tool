<script lang="ts">
	import { goto } from '$app/navigation';
	import Plus from '@lucide/svelte/icons/plus';
	import { ACCEPTED_IMAGE_TYPES } from '$lib/components/File/images';
	import type { SeriesMetadata } from '$lib/stores/EditorApi';
	import NewChapterDialog from './NewChapterDialog.svelte';

	interface Props {
		label: string;
		/** All series, to add the chapter to one of them. */
		series: SeriesMetadata[];
		/** The series the chapter goes in, if that is settled. */
		into?: SeriesMetadata;
		error: string;
	}

	let { label, series, into, error = $bindable() }: Props = $props();

	let fileInput = $state<HTMLInputElement | null>(null);
	let selectedFiles = $state<File[]>([]);
	let isDraggingFiles = $state(false);

	function selectFiles(files: FileList | null | undefined) {
		const all = Array.from(files ?? []);
		const images = all.filter((file) => ACCEPTED_IMAGE_TYPES.includes(file.type));
		error = all.length > 0 && images.length === 0 ? 'Pages must be PNG, JPG or WebP images.' : '';
		selectedFiles = images;
	}

	function hasFiles(e: DragEvent) {
		return e.dataTransfer?.types.includes('Files') ?? false;
	}

	function handleDragOver(e: DragEvent) {
		if (!hasFiles(e)) return;
		e.preventDefault();
		isDraggingFiles = selectedFiles.length === 0;
	}

	function handleDrop(e: DragEvent) {
		if (!hasFiles(e)) return;
		e.preventDefault();
		if (isDraggingFiles) selectFiles(e.dataTransfer?.files);
		isDraggingFiles = false;
	}
</script>

<svelte:window
	ondragover={handleDragOver}
	ondragleave={(e) => {
		// relatedTarget is null only when the pointer leaves the window
		if (!e.relatedTarget) isDraggingFiles = false;
	}}
	ondrop={handleDrop}
/>

<input
	bind:this={fileInput}
	type="file"
	accept={ACCEPTED_IMAGE_TYPES.join(', ')}
	multiple
	class="hidden"
	onchange={(e) => {
		selectFiles(e.currentTarget.files);
		e.currentTarget.value = '';
	}}
/>

<button
	class="focus-visible:ring-primary ring-offset-surface flex aspect-[5/7] w-full cursor-pointer flex-col items-center justify-center gap-2 rounded-md border-2 border-dashed p-4 text-center transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none
	{isDraggingFiles
		? 'border-primary bg-accent/40'
		: 'hover:border-primary hover:bg-accent/20 border-line-heavy bg-surface'}"
	onclick={() => fileInput?.click()}
>
	<Plus class="text-primary h-7 w-7" />
	<span class="text-primary text-sm font-semibold">
		{isDraggingFiles ? 'Drop to add pages' : label}
	</span>
	<span class="text-soft text-xs">Choose pages or drop them here. PNG, JPG or WebP.</span>
</button>

<NewChapterDialog
	bind:files={selectedFiles}
	series={series}
	into={into}
	oncreated={() => goto('/editor')}
/>

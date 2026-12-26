<script lang="ts">
	import { editorState } from '$lib/stores/Editor.svelte';
	import { apiCreateSeries, apiUpdateSeries, type SeriesMetadata } from '$lib/stores/EditorApi';
	import { field } from './field';
	import { focusAll } from './focusAll';
	import { LANGUAGES, type Language } from './languages';
	import Modal from './Modal.svelte';

	interface Props {
		/** The series to edit. Without one, the window makes a new series. */
		series?: SeriesMetadata;
		/** All series, to notice a name that is already used. */
		all: SeriesMetadata[];
		onclose: () => void;
		/** Gets the id of the series. */
		onsaved: (seriesId: string) => Promise<void>;
	}

	let { series, all, onclose, onsaved }: Props = $props();

	// The window is made anew each time it opens
	// svelte-ignore state_referenced_locally
	let name = $state(series?.name ?? '');
	// svelte-ignore state_referenced_locally
	let language = $state<Language>(series?.language ?? 'ja');

	let isTaken = $derived(
		all.some(
			(s) =>
				s.series_id !== series?.series_id &&
				s.name.trim().toLowerCase() === name.trim().toLowerCase()
		)
	);

	async function save() {
		const values = { name: name.trim(), language };
		if (!series) return onsaved(await apiCreateSeries(values));
		await apiUpdateSeries(series.series_id, values);
		if (editorState.series?.id === series.series_id) editorState.series.name = values.name;
		await onsaved(series.series_id);
	}
</script>

<Modal
	title={series ? 'Edit series' : 'New series'}
	action={series ? 'Save' : 'Create series'}
	isReady={Boolean(name.trim())}
	onaction={save}
	onclose={onclose}
>
	<label class="mb-4 block text-sm">
		<span class="text-strong mb-1 block font-semibold">Name</span>
		<input
			type="text"
			bind:value={name}
			placeholder="Name of the manga"
			class={field}
			use:focusAll
		/>
		{#if isTaken}
			<span class="text-muted mt-1 block text-xs">You already have a series with this name.</span>
		{/if}
	</label>
	<label class="block text-sm">
		<span class="text-strong mb-1 block font-semibold">Language of the raw pages</span>
		<select bind:value={language} class={field}>
			{#each Object.entries(LANGUAGES) as [code, label] (code)}
				<option value={code}>{label}</option>
			{/each}
		</select>
		{#if language !== 'ja'}
			<span class="text-muted mt-1 block text-xs">
				Bubblewright can only read Japanese for now. In other languages you have to type the text in
				yourself.
			</span>
		{/if}
	</label>
</Modal>

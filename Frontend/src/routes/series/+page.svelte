<script lang="ts">
	import { goto, replaceState } from '$app/navigation';
	import { onDestroy, onMount, untrack } from 'svelte';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import FileDown from '@lucide/svelte/icons/file-down';
	import FileUp from '@lucide/svelte/icons/file-up';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Redo from '@lucide/svelte/icons/redo';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Undo from '@lucide/svelte/icons/undo';
	import { Button, editorState } from '$lib';
	import DeleteSeriesDialog from '$lib/components/Library/DeleteSeriesDialog.svelte';
	import LibraryScreen from '$lib/components/Library/LibraryScreen.svelte';
	import SeriesDialog from '$lib/components/Library/SeriesDialog.svelte';
	import { count } from '$lib/components/Library/editedAgo';
	import { LANGUAGES } from '$lib/components/Library/languages';
	import ChaptersTab from '$lib/components/Series/ChaptersTab.svelte';
	import CharactersTab from '$lib/components/Series/CharactersTab.svelte';
	import FillInDialog from '$lib/components/Series/FillInDialog.svelte';
	import GeminiTab from '$lib/components/Series/GeminiTab.svelte';
	import NameChangeDialog from '$lib/components/Series/NameChangeDialog.svelte';
	import StoryTab from '$lib/components/Series/StoryTab.svelte';
	import SuggestionsDialog from '$lib/components/Series/SuggestionsDialog.svelte';
	import TermList from '$lib/components/Series/TermList.svelte';
	import { toFileName } from '$lib/export/fileName';
	import { addStory, changeName } from '$lib/series/story';
	import { acceptSuggestions } from '$lib/series/suggestions';
	import {
		apiChangeTexts,
		apiExportStory,
		apiForgetSuggestions,
		apiListSeries,
		apiReadStoryFile,
		apiSeriesTexts,
		apiUpdateChapter,
		apiWaitingSuggestions,
		type SeriesMetadata,
		type TextChange,
		type WaitingSuggestions
	} from '$lib/stores/EditorApi';
	import { seriesState } from '$lib/stores/Series.svelte';

	const TABS = [
		['chapters', 'Chapters'],
		['characters', 'Characters'],
		['terms', 'Terms and jokes'],
		['story', 'Story'],
		['gemini', 'What Gemini sees']
	] as const;
	type Tab = (typeof TABS)[number][0];

	let all = $state<SeriesMetadata[] | null>(null);
	let id = $state('');
	let tab = $state<Tab>('chapters');
	let series = $derived(all?.find((s) => s.series_id === id));
	let story = $derived(seriesState.id === id ? seriesState.story : null);
	let openChapter = $derived(
		series?.chapters.find((c) => c.workspace_id === editorState.workspaceId)
	);

	let error = $state('');
	let isEditing = $state(false);
	let isDeleting = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	/** A new name that is still the old one on translated pages. */
	let renaming = $state<{ before: string; after: string; changes: TextChange[] } | null>(null);
	/** What was just done, with a way back if there is one. */
	let done = $state<{ text: string; undo?: () => Promise<void> } | null>(null);

	/** Suggestions from chapters that the user has not looked at yet. */
	let waiting = $state<WaitingSuggestions[]>([]);
	let reviewing = $state<WaitingSuggestions | null>(null);
	let isFillingIn = $state(false);
	let charactersTab = $state<CharactersTab | null>(null);

	onMount(() => {
		// Read here, as the page is built before anyone has asked for a series
		const asked = new URLSearchParams(location.search);
		id = asked.get('id') ?? '';
		tab = TABS.find(([name]) => name === asked.get('tab'))?.[0] ?? 'chapters';
	});

	onDestroy(() => seriesState.flush());

	$effect(() => {
		const seriesId = id;
		if (seriesId) untrack(() => loadStory(seriesId));
	});

	async function loadStory(seriesId: string) {
		try {
			await seriesState.open(seriesId);
			waiting = await apiWaitingSuggestions(seriesId);
		} catch (err) {
			console.error('Failed to load the series:', err);
			error = 'The characters and notes could not be loaded. Check the server, then reload.';
		}
	}

	async function showSuggestions(isClosed: boolean) {
		waiting = await apiWaitingSuggestions(id);
		// Whoever closed the window is doing something else, and sees that they are waiting
		if (isClosed) return;
		isFillingIn = false;
		reviewing = waiting.at(-1) ?? null;
	}

	async function addSuggestions(chosen: Set<string>, withSummary: boolean) {
		if (!reviewing) return;
		const { workspace_id, story: suggested, summary } = reviewing;
		seriesState.edit(`suggestions ${Date.now()}`, (s) => acceptSuggestions(s, suggested, chosen));
		await seriesState.flush();
		if (seriesState.saving !== 'saved') throw new Error('The series could not be saved.');
		if (withSummary) {
			await apiUpdateChapter(workspace_id, { summary });
			const chapter = series?.chapters.find((c) => c.workspace_id === workspace_id);
			if (chapter) chapter.summary = summary;
		}
		// Only now, so that nothing is lost if one of these fails
		await apiForgetSuggestions(id, workspace_id);
		waiting = await apiWaitingSuggestions(id);
		reviewing = null;
		charactersTab?.showAll();
	}

	function show(name: Tab) {
		tab = name;
		replaceState(`/series?id=${id}&tab=${name}`, {});
	}

	/** Moving its last chapter away can remove a series, and then the one it went to is shown. */
	async function movedTo(seriesId: string) {
		if (series) return;
		id = seriesId;
		await goto(`/series?id=${id}`, { replaceState: true });
	}

	async function offerNewName(before: string, after: string) {
		done = null;
		if (!before.trim() || !after.trim() || before.trim() === after.trim()) return;
		try {
			const changes = (await apiSeriesTexts(id))
				.map((t) => ({ ...t, before: t.text, after: changeName(t.text, before, after) }))
				.filter((t) => t.before !== t.after);
			if (changes.length) renaming = { before: before.trim(), after: after.trim(), changes };
		} catch (err) {
			console.error('Failed to look for the name:', err);
		}
	}

	async function changeTexts(changes: TextChange[]) {
		const changed = await apiChangeTexts(id, changes);
		// The editor would otherwise save the old text again
		await editorState.reloadIfOpen(changes.map((c) => c.workspace_id));
		return changed;
	}

	async function useNewName() {
		const { changes } = renaming!;
		const changed = await changeTexts(changes);
		renaming = null;
		done = {
			text: `Changed ${count(changed, 'text')}.`,
			undo: async () => {
				const back = changes.map((c) => ({ ...c, before: c.after, after: c.before }));
				done = { text: `Changed ${count(await changeTexts(back), 'text')} back.` };
			}
		};
	}

	async function exportStory() {
		error = '';
		try {
			await seriesState.flush();
			const contents = JSON.stringify(await apiExportStory(id), null, 1);
			const url = URL.createObjectURL(new Blob([contents], { type: 'application/json' }));
			const link = document.createElement('a');
			link.href = url;
			link.download = `${toFileName(series!.name)} - characters and terms.json`;
			link.click();
			setTimeout(() => URL.revokeObjectURL(url), 10_000);
		} catch (err) {
			console.error('Failed to export the series:', err);
			error = 'The file could not be made. Check that the server is running, then try again.';
		}
	}

	async function importStory(file: File | undefined) {
		if (!file) return;
		error = '';
		done = null;
		try {
			const other = await apiReadStoryFile(id, JSON.parse(await file.text()));
			seriesState.edit(`import ${Date.now()}`, (s) => addStory(s, other));
			done = {
				text: `Added what was new in ${file.name}.`,
				undo: async () => {
					seriesState.undo();
					done = null;
				}
			};
		} catch (err) {
			console.error('Failed to import a series:', err);
			error = `${file.name} could not be read. Choose a file made with Export in Bubblewright.`;
		}
	}

	function handleKeys(e: KeyboardEvent) {
		if (tab === 'chapters' || !(e.ctrlKey || e.metaKey) || e.altKey) return;
		if ((e.target as HTMLElement).closest('input, textarea, [role=dialog]')) return;
		const key = e.key.toLowerCase();
		if (key !== 'z' && key !== 'y') return;
		e.preventDefault();
		if (key === 'y' || e.shiftKey) seriesState.redo();
		else seriesState.undo();
	}
</script>

<svelte:window
	onkeydown={handleKeys}
	onbeforeunload={(e) => {
		if (seriesState.saving === 'saved') return;
		seriesState.flush();
		e.preventDefault();
	}}
/>

<LibraryScreen bind:series={all} isWide>
	<div class="flex items-center justify-between gap-4 text-sm">
		<a href="/" class="text-soft hover:text-ink inline-flex items-center gap-1.5">
			<ArrowLeft class="h-4 w-4" />
			All series
		</a>
		{#if openChapter}
			<a href="/editor" class="text-soft hover:text-ink">Back to {openChapter.name}</a>
		{/if}
	</div>
	{#if all && series}
		<div class="mt-3 flex min-h-9 items-center gap-2">
			<h2 class="text-primary min-w-0 truncate text-xl font-semibold">{series.name}</h2>
			<span class="text-soft text-sm">{LANGUAGES[series.language]}</span>
			<Button
				variant="ghost"
				size="icon"
				class="h-8 w-8 shrink-0"
				title="Edit series"
				icon={Pencil}
				onclick={() => (isEditing = true)}
			/>
			<Button
				variant="ghost"
				size="icon"
				class="h-8 w-8 shrink-0"
				title="Delete series"
				icon={Trash2}
				onclick={() => (isDeleting = true)}
			/>
		</div>

		<div class="border-line-strong mt-3 flex flex-wrap items-end justify-between gap-x-6 border-b">
			<div role="tablist" aria-label="Parts of the series" class="flex gap-6">
				{#each TABS as [name, label] (name)}
					<button
						role="tab"
						aria-selected={tab === name}
						class="focus-visible:ring-primary -mb-px cursor-pointer rounded-t border-b-2 px-1 py-2 text-sm font-medium focus-visible:ring-2 focus-visible:outline-none {tab ===
						name
							? 'border-primary text-primary'
							: 'text-soft hover:text-ink border-transparent'}"
						onclick={() => show(name)}
					>
						{label}
					</button>
				{/each}
			</div>
			{#if tab !== 'chapters' && story}
				<div class="flex items-center gap-1 pb-1">
					{#if seriesState.saving === 'failed'}
						<span role="alert" class="text-danger text-sm">Not saved.</span>
						<Button variant="link" size="sm" class="px-2" onclick={() => seriesState.flush()}>
							Try again
						</Button>
					{:else}
						<span class="text-muted mr-2 text-sm">
							{seriesState.saving === 'saved' ? 'Saved' : 'Saving...'}
						</span>
					{/if}
					<Button
						variant="outline"
						size="sm"
						class="mr-2 h-8"
						title={series.chapters.length
							? 'Let Gemini suggest characters, terms and a summary'
							: 'Add a chapter first'}
						icon={Sparkles}
						disabled={series.chapters.length === 0}
						onclick={() => (isFillingIn = true)}
					>
						Fill in from a chapter
					</Button>
					<Button
						variant="ghost"
						size="icon"
						class="h-8 w-8"
						title="Undo (Ctrl+Z)"
						icon={Undo}
						disabled={!seriesState.canUndo}
						onclick={() => seriesState.undo()}
					/>
					<Button
						variant="ghost"
						size="icon"
						class="h-8 w-8"
						title="Redo (Ctrl+Y)"
						icon={Redo}
						disabled={!seriesState.canRedo}
						onclick={() => seriesState.redo()}
					/>
					<Button
						variant="ghost"
						size="sm"
						class="h-8"
						title="Add characters, terms and notes from a file"
						icon={FileUp}
						onclick={() => fileInput?.click()}>Import</Button
					>
					<Button
						variant="ghost"
						size="sm"
						class="h-8"
						title="Save characters, terms and notes in a file. Pages are not in it."
						icon={FileDown}
						onclick={exportStory}>Export</Button
					>
					<input
						bind:this={fileInput}
						type="file"
						accept=".json,application/json"
						class="hidden"
						aria-label="File to import"
						onchange={(e) => {
							importStory(e.currentTarget.files?.[0]);
							e.currentTarget.value = '';
						}}
					/>
				</div>
			{/if}
		</div>

		{#if error}
			<p role="alert" class="text-danger mt-3 text-sm">{error}</p>
		{/if}
		{#if waiting.length && story && tab !== 'chapters'}
			<div
				role="status"
				class="border-line-soft bg-surface text-ink mt-4 flex items-center justify-between gap-4 rounded-lg border px-4 py-2 text-sm"
			>
				Suggestions from {waiting.map((w) => w.chapter).join(', ')} are waiting for you.
				<Button size="sm" class="h-8" onclick={() => (reviewing = waiting[0])}>Look at them</Button>
			</div>
		{/if}
		{#if done}
			<p role="status" class="text-strong mt-3 text-sm">
				{done.text}
				{#if done.undo}
					<button class="text-primary cursor-pointer font-semibold underline" onclick={done.undo}>
						Undo
					</button>
				{/if}
			</p>
		{/if}

		<div class="mt-5 flex flex-1 flex-col">
			{#if tab === 'chapters'}
				<ChaptersTab bind:all={all} series={series} bind:error={error} onmoved={movedTo} />
			{:else if story}
				{#if tab === 'characters'}
					<CharactersTab
						bind:this={charactersTab}
						story={story}
						chapters={series.chapters}
						onrenamed={offerNewName}
					/>
				{:else if tab === 'terms'}
					<div class="flex max-w-4xl flex-col gap-10">
						<TermList
							title="Terms"
							about="Names of places, schools, attacks and other words that must be the same on every page."
							one="term"
							list="terms"
							terms={story.terms}
							examples={{
								source: '生徒会',
								target: 'student council',
								note: 'Not "student government"'
							}}
							onrenamed={offerNewName}
						/>
						<TermList
							title="Running jokes"
							about="Lines that come back, puns and catchphrases, so they stay recognisable."
							one="joke"
							list="jokes"
							terms={story.jokes}
							examples={{
								source: 'やれやれ',
								target: 'good grief',
								note: 'He says it before every fight'
							}}
						/>
					</div>
				{:else if tab === 'story'}
					<StoryTab story={story} chapters={series.chapters} />
				{:else}
					<GeminiTab chapters={series.chapters} />
				{/if}
			{/if}
		</div>
	{:else}
		<p class="text-soft mt-6 text-sm">This series is not here any more.</p>
	{/if}
</LibraryScreen>

{#if renaming}
	<NameChangeDialog {...renaming} onclose={() => (renaming = null)} onagreed={useNewName} />
{/if}

{#if isFillingIn && series}
	<FillInDialog
		chapters={series.chapters}
		onclose={() => (isFillingIn = false)}
		onfilled={showSuggestions}
		onfailed={(message) => (error = message)}
	/>
{:else if reviewing && story && series}
	<SuggestionsDialog
		story={story}
		waiting={reviewing}
		chapter={series.chapters.find((c) => c.workspace_id === reviewing?.workspace_id)}
		onclose={() => (reviewing = null)}
		onadd={addSuggestions}
	/>
{/if}

{#if isEditing && all && series}
	<SeriesDialog
		series={series}
		all={all}
		onclose={() => (isEditing = false)}
		onsaved={async () => {
			all = await apiListSeries();
			isEditing = false;
		}}
	/>
{:else if isDeleting && series}
	<DeleteSeriesDialog
		series={series}
		onclose={() => (isDeleting = false)}
		ondeleted={() => goto('/', { replaceState: true })}
	/>
{/if}

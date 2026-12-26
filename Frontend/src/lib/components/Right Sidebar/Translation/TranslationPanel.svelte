<script lang="ts">
	import SfxSwitch from '../SfxSwitch.svelte';
	import TranslationWait from './TranslationWait.svelte';
	import Languages from '@lucide/svelte/icons/languages';
	import Scan from '@lucide/svelte/icons/scan';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import Users from '@lucide/svelte/icons/users';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
	import ScanText from '@lucide/svelte/icons/scan-text';
	import { Button, editorState, historyManager } from '$lib';
	import { Separator } from 'bits-ui';

	let bubbles = $derived(editorState.activePage?.bubbles || []);
	let totalBubbles = $derived(bubbles.length);

	let activeBubbleIndex = $derived.by(() => {
		if (bubbles.length === 0) return -1;
		const idx = bubbles.findIndex((b) => b.id === editorState.activeBubbleId);
		return idx !== -1 ? idx : 0;
	});

	let activeBubble = $derived(bubbles[activeBubbleIndex]);
	let hasOcrText = $derived(bubbles.some((b) => b.ja_text?.trim()));
	let hasTranslation = $derived(bubbles.some((b) => b.en_text?.trim()));
	let missing = $derived(bubbles.filter((b) => !b.en_text?.trim()).length);

	/** How the last run on a page went, if that is not clear from the texts. */
	let note = $state<{ pageId: string; text: string } | null>(null);

	$effect(() => {
		if (
			bubbles.length > 0 &&
			(editorState.activeBubbleId === null ||
				!bubbles.some((b) => b.id === editorState.activeBubbleId))
		) {
			editorState.activeBubbleId = bubbles[0].id;
		}
	});

	function handlePrev() {
		if (totalBubbles === 0) return;
		const newIdx = (activeBubbleIndex - 1 + totalBubbles) % totalBubbles;
		editorState.activeBubbleId = bubbles[newIdx].id;
	}

	function handleNext() {
		if (totalBubbles === 0) return;
		const newIdx = (activeBubbleIndex + 1) % totalBubbles;
		editorState.activeBubbleId = bubbles[newIdx].id;
	}

	let isBusy = $derived(
		editorState.isProcessing || editorState.isOcrProcessing || editorState.isTranslating
	);

	/** Reads and translates what is missing or was corrected, or only one text. The rest of the
	 * page is left alone and not paid for again. */
	async function handleTranslate(bubbleId?: number) {
		const page = editorState.activePage;
		if (!page) return;
		note = null;
		const say = (text: string) => (note = { pageId: page.pageId, text });
		const which = bubbleId === undefined ? {} : { bubble_id: bubbleId };
		const asked = () =>
			page.bubbles.filter((b) => (bubbleId === undefined ? true : b.id === bubbleId));

		const isUnread = asked().some((b) => !b.ja_text?.trim() && !b.en_text?.trim());
		if (isUnread && !(await editorState.runOcr(page, which))) return;
		if (!page.bubbles.some((b) => b.ja_text?.trim())) {
			say('No Japanese could be read. Check the shapes, or type it in yourself.');
			return;
		}
		const translated = await editorState.runTranslation(page, which);
		if (translated === null) return;

		const left = asked().filter((b) => !b.en_text?.trim());
		if (left.length) {
			if (page.pageId === editorState.activePageId) editorState.activeBubbleId = left[0].id;
			say(
				`${left.length === 1 ? '1 text still has' : `${left.length} texts still have`} no translation. Check the Japanese, or type the English yourself.`
			);
		} else if (translated === 0) {
			say('Everything is translated already, so nothing was sent.');
		}
	}

	async function handleReadAgain() {
		if (confirm('Read all Japanese on this page again? It is free, but replaces what you corrected.')) {
			note = null;
			await editorState.runOcr(editorState.activePage, { again: true });
		}
	}

	async function handleTranslateAgain() {
		if (
			confirm(
				'Translate the whole page again? This uses tokens and replaces the English, including your own changes.'
			)
		) {
			note = null;
			await editorState.runTranslation(editorState.activePage, { again: true });
		}
	}

	async function handleDetectClick() {
		editorState.setActiveSession('detection');
		await editorState.detectBubbles();
	}

	let textPendingSnapshot: any = null;
	let typingTimeout: any = null;

	function handleTextFocus() {
		if (editorState.activePageId) {
			textPendingSnapshot = historyManager.captureSnapshot(editorState.activePageId);
		}
	}

	function handleTextInput() {
		if (typingTimeout) clearTimeout(typingTimeout);
		typingTimeout = setTimeout(() => {
			if (!textPendingSnapshot || !editorState.activePageId) return;
			const currentSnapshot = historyManager.captureSnapshot(editorState.activePageId);
			if (currentSnapshot && JSON.stringify(currentSnapshot) !== JSON.stringify(textPendingSnapshot)) {
				historyManager.pushSnapshot(textPendingSnapshot);
				textPendingSnapshot = currentSnapshot;
			}
		}, 1000);
		editorState.saveBubbles();
	}

	function handleTextBlur() {
		if (typingTimeout) clearTimeout(typingTimeout);
		if (textPendingSnapshot && editorState.activePageId) {
			const currentSnapshot = historyManager.captureSnapshot(editorState.activePageId);
			if (currentSnapshot && JSON.stringify(currentSnapshot) !== JSON.stringify(textPendingSnapshot)) {
				historyManager.pushSnapshot(textPendingSnapshot);
			}
			textPendingSnapshot = null;
		}
	}
</script>

{#if editorState.activePage && !editorState.activePage.detected}
	<div
		class="border-primary-border ring-accent flex h-auto flex-col items-center justify-center gap-6 rounded-lg border-2 bg-surface p-6 text-center ring-1"
	>
		<div class="bg-accent/10 text-accent-ink flex h-16 w-16 items-center justify-center rounded-full">
			<ScanText class="h-8 w-8" />
		</div>
		<div class="flex flex-col gap-2">
			<h3 class="text-lg font-bold text-ink">Detection Required</h3>
			<p class="max-w-[280px] text-sm text-muted">
				To translate text, we first need to detect speech bubbles on this page.
			</p>
		</div>
		<Button
			class="flex w-full items-center justify-center gap-2 shadow-sm"
			onclick={handleDetectClick}
			disabled={editorState.isProcessing}
		>
			{#if editorState.isProcessing}
				<Loader2 class="h-4 w-4 animate-spin" />
				Detecting...
			{:else}
				<ScanText class="h-4 w-4" />
				Detect Speech Bubbles
			{/if}
		</Button>
	</div>
{:else}
	<div
		class="border-primary-border ring-accent flex h-auto flex-col gap-5 rounded-lg border-2 bg-surface p-4 ring-1"
	>
		<div class="flex flex-col gap-6">
			<div class="flex flex-row items-center justify-between">
				<div class="ml-1 flex flex-row items-center gap-4">
					<Languages class="text-accent-ink h-5 w-5" />
					<p class="font-semibold text-ink">Translation Panel</p>
				</div>
				<div class="flex flex-row gap-2">
					<Button
						class="h-8 w-8 rounded-full p-2"
						variant="outline"
						onclick={handlePrev}
						disabled={totalBubbles <= 1}
					>
						<ChevronLeft class="h-4 w-4" />
					</Button>
					<Button
						class="h-8 w-8 rounded-full p-2"
						variant="outline"
						onclick={handleNext}
						disabled={totalBubbles <= 1}
					>
						<ChevronRight class="h-4 w-4" />
					</Button>
				</div>
			</div>

			<div class="flex w-full flex-col gap-3">
				<Button
					variant="ghost"
					class="border-primary-border hover:border-accent hover:text-accent-ink hover:bg-accent/5 flex w-full flex-row gap-3 border-2"
					title="Reads and translates only what has no translation yet, or whose Japanese you corrected"
					onclick={() => handleTranslate()}
					disabled={isBusy || totalBubbles === 0}
				>
					{#if editorState.isOcrProcessing}
						<Loader2 class="text-accent-ink h-4 w-4 animate-spin" />
						<p class="text-accent-ink">Reading...</p>
					{:else if editorState.isTranslating}
						<Loader2 class="text-accent-ink h-4 w-4 animate-spin" />
						<p class="text-accent-ink">Translating...</p>
					{:else}
						<Languages class="h-4 w-4" />
						<p>
							{#if !hasOcrText && !hasTranslation}
								Read and Translate Page
							{:else if missing === 0}
								Translate Corrections
							{:else if !hasTranslation}
								Translate Page
							{:else}
								Translate {missing} Missing
							{/if}
						</p>
					{/if}
				</Button>
				{#if note && note.pageId === editorState.activePageId && !isBusy}
					<p role="status" class="text-soft px-1 text-sm">{note.text}</p>
				{/if}
				{#if hasOcrText}
					<div class="flex flex-wrap gap-2">
						<Button
							variant="ghost"
							size="sm"
							class="border-primary-border h-8 flex-1 border text-xs"
							title="Reads all Japanese on this page again. Free."
							onclick={handleReadAgain}
							disabled={isBusy}
						>
							<Scan />Read all again
						</Button>
						{#if hasTranslation}
							<Button
								variant="ghost"
								size="sm"
								class="border-primary-border h-8 flex-1 border text-xs"
								title="Sends the whole page to Gemini again, and is paid for again"
								onclick={handleTranslateAgain}
								disabled={isBusy}
							>
								<RotateCcw />Translate all again
							</Button>
						{/if}
					</div>
				{/if}
				<TranslationWait />
				{#if editorState.series}
					<Button
						variant="ghost"
						class="border-primary-border flex w-full flex-row gap-3 border-2 hover:border-transparent"
						title={`What ${editorState.series.name} knows for the translator`}
						href={`/series?id=${editorState.series.id}&tab=characters`}
					>
						<Users class="h-4 w-4" />
						<p>Characters and Terms</p>
					</Button>
				{/if}
			</div>

			<Separator.Root orientation="horizontal" class="h-[2px] w-full shrink-0 bg-control" />

			<div class="flex w-full flex-row justify-between px-1">
				<p class="text-sm font-semibold text-ink">Speech Bubbles</p>
				<p class="text-sm font-semibold text-ink">
					{totalBubbles > 0 ? activeBubbleIndex + 1 : 0} of {totalBubbles}
				</p>
			</div>

			<div class="flex flex-col gap-2 px-1">
				<div class="flex items-center justify-between">
					<p class="text-sm font-semibold text-ink">Original Text (JA)</p>
					<Button
						variant="ghost"
						size="sm"
						class="h-6 px-2 text-xs"
						title="Read this text only, for example after changing its shape. Free."
						onclick={() =>
							editorState.runOcr(editorState.activePage, { bubble_id: activeBubble.id })}
						disabled={isBusy || !activeBubble}
					>
						<Scan />{activeBubble?.ja_text?.trim() ? 'Read again' : 'Read'}
					</Button>
				</div>
				<SfxSwitch />
				{#if editorState.activePage && activeBubbleIndex >= 0}
					<textarea
						bind:value={editorState.activePage.bubbles[activeBubbleIndex].ja_text}
						onfocus={handleTextFocus}
						oninput={handleTextInput}
						onblur={handleTextBlur}
						class="border-primary-border focus:outline-accent focus:ring-accent w-full resize-none rounded-lg border bg-surface px-3 py-2 text-start text-sm text-ink focus:ring-1"
						rows="3"
						placeholder="Enter Japanese text..."
					></textarea>
				{:else}
					<textarea
						value=""
						disabled
						class="border-primary-border w-full resize-none rounded-lg border bg-sunken px-3 py-2 text-start text-sm text-faint"
						rows="3"
						placeholder="No speech bubbles found on this page."
					></textarea>
				{/if}
			</div>

			<div class="flex flex-col gap-2 px-1">
				<div class="flex items-center justify-between">
					<p class="text-sm font-semibold text-ink">Translation (EN)</p>
					<Button
						variant="ghost"
						size="sm"
						class="h-6 px-2 text-xs"
						title={activeBubble?.en_text?.trim()
							? 'Ask Gemini again for this text only. It thinks a little longer, so this can cost as much as a whole page.'
							: 'Read and translate this text only'}
						onclick={() => handleTranslate(activeBubble.id)}
						disabled={isBusy ||
							!activeBubble ||
							Boolean(activeBubble.en_text?.trim() && !activeBubble.ja_text?.trim())}
					>
						{#if activeBubble?.en_text?.trim()}
							<RotateCcw />Translate again
						{:else}
							<Languages />Translate this one
						{/if}
					</Button>
				</div>
				{#if editorState.activePage && activeBubbleIndex >= 0}
					<textarea
						bind:value={editorState.activePage.bubbles[activeBubbleIndex].en_text}
						onfocus={handleTextFocus}
						oninput={handleTextInput}
						onblur={handleTextBlur}
						class="border-primary-border focus:outline-accent focus:ring-accent w-full resize-none rounded-lg border bg-surface px-3 py-2 text-start text-sm text-ink focus:ring-1"
						rows="3"
						placeholder="Enter English translation..."
					></textarea>
				{:else}
					<textarea
						value=""
						disabled
						class="border-primary-border w-full resize-none rounded-lg border bg-sunken px-3 py-2 text-start text-sm text-faint"
						rows="3"
						placeholder="No speech bubbles found on this page."
					></textarea>
				{/if}
			</div>

			<div>
				<Button
					class="w-full"
					onclick={() => editorState.saveBubbles()}
					disabled={totalBubbles === 0}
				>
					<p>Apply Translation</p>
				</Button>
			</div>
		</div>
	</div>
{/if}

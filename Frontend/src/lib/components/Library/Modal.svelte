<script lang="ts">
	import type { Snippet } from 'svelte';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import { Button } from '$lib';

	interface Props {
		title: string;
		/** What the button that finishes says. */
		action: string;
		/** What the button that closes says. */
		cancel?: string;
		isDangerous?: boolean;
		isWide?: boolean;
		isReady?: boolean;
		/** Does the work. If it fails, the window stays open and says so. */
		onaction: () => Promise<void>;
		onclose: () => void;
		children: Snippet;
	}

	let {
		title,
		action,
		cancel = 'Cancel',
		isDangerous = false,
		isWide = false,
		isReady = true,
		onaction,
		onclose,
		children
	}: Props = $props();

	const id = $props.id();
	let isWorking = $state(false);
	let error = $state('');

	async function work(e: SubmitEvent) {
		e.preventDefault();
		if (!isReady || isWorking) return;
		isWorking = true;
		error = '';
		try {
			await onaction();
		} catch (err) {
			console.error(`"${action}" failed:`, err);
			error =
				err instanceof Error && err.name === 'Refused'
					? err.message
					: 'That did not work. Check that the server is running, then try again.';
		} finally {
			isWorking = false;
		}
	}

	/** The keyboard starts in the window; on Cancel if the action can't be undone. */
	function takeFocus(node: HTMLElement) {
		if (!node.contains(document.activeElement)) node.querySelector<HTMLElement>('button')?.focus();
	}
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && !isWorking && onclose()} />

<div class="fixed inset-0 z-[100] flex items-center justify-center bg-black/50">
	<div
		role="dialog"
		aria-modal="true"
		aria-labelledby={id}
		class="border-line-soft bg-surface text-ink max-h-[95vh] w-[90vw] overflow-y-auto rounded-2xl border p-6 shadow-2xl {isWide
			? 'max-w-3xl'
			: 'max-w-md'}"
		use:takeFocus
	>
		<form onsubmit={work}>
			<h3 id={id} class="text-ink mb-4 text-lg font-bold break-words">{title}</h3>
			<fieldset disabled={isWorking}>
				{@render children()}
			</fieldset>
			{#if error}
				<p role="alert" class="text-danger mt-2 text-sm">{error}</p>
			{/if}
			<div class="mt-5 flex justify-end gap-3">
				<Button variant="outline" size="sm" type="button" onclick={onclose} disabled={isWorking}>
					{cancel}
				</Button>
				<Button
					variant={isDangerous ? 'destructive' : 'default'}
					size="sm"
					type="submit"
					disabled={!isReady || isWorking}
				>
					{#if isWorking}<Loader2 class="animate-spin" />{/if}
					{action}
				</Button>
			</div>
		</form>
	</div>
</div>

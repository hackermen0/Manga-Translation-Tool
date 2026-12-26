<script lang="ts">
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import Plus from '@lucide/svelte/icons/plus';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import { INCLUDED, infoOf } from '$lib/fonts/catalogue';
	import { fonts } from '$lib/stores/Fonts.svelte';
	import Button from '$lib/components/ui/Button.svelte';

	let { value, onchange }: { value: string; onchange: (family: string) => void } = $props();

	let input: HTMLInputElement;
	let busy = $state<'adding' | 'listing' | null>(null);
	let added = $state<string[]>([]);
	let problems = $state<string[]>([]);

	const included = INCLUDED.map((f) => f.name);
	let system = $derived(fonts.system.filter((f) => !fonts.has(f)));
	let isMissing = $derived(fonts.asked && !fonts.isAvailable(value));
	let isListed = $derived(fonts.has(value) || system.includes(value));
	let info = $derived(infoOf(value));

	async function add(files: File[]) {
		if (files.length === 0) return;
		busy = 'adding';
		problems = [];
		const names = new Set<string>();
		for (const file of files) {
			try {
				names.add(await fonts.add(file));
			} catch (error) {
				problems.push(`${file.name}: ${(error as Error).message}`);
			}
		}
		added = [...names];
		busy = null;
	}

	async function remove() {
		const question = `Remove ${value} from Bubblewright? Text set in it will be shown in another font until you add it again. Your own copy of the file is not touched.`;
		if (!confirm(question)) return;
		added = problems = [];
		try {
			await fonts.remove(value);
		} catch {
			problems = [`${value} could not be removed. Is the server running?`];
		}
	}

	async function listSystemFonts() {
		added = problems = [];
		if (!('queryLocalFonts' in window)) {
			problems = [
				'This browser can’t list installed fonts. Use Chrome or Edge, or add the font file.'
			];
			return;
		}
		busy = 'listing';
		try {
			await fonts.loadSystem();
		} catch {
			problems = [
				'The installed fonts could not be listed. The browser may have been denied permission.'
			];
		}
		busy = null;
	}
</script>

{#snippet group(label: string, families: string[])}
	{#if families.length > 0}
		<optgroup label={label}>
			{#each families as family (family)}
				<option value={family} style="font-family: '{family}', sans-serif;">{family}</option>
			{/each}
		</optgroup>
	{/if}
{/snippet}

<div class="flex flex-col gap-2 px-1">
	<label for="font-family" class="text-ink text-sm font-semibold">Font Family</label>
	<select
		id="font-family"
		value={value}
		onchange={(e) => onchange(e.currentTarget.value)}
		class="border-primary-border focus:outline-accent focus:ring-accent bg-surface text-ink w-full rounded-lg border px-3 py-2 text-sm focus:ring-1"
	>
		{#if !isListed}
			<option value={value}>{value}{isMissing ? ' (missing)' : ''}</option>
		{/if}
		{@render group('Your fonts', fonts.families)}
		{@render group('Included', included)}
		{@render group('Installed on this computer', system)}
	</select>

	{#if isMissing}
		<p
			class="text-ink flex gap-2 rounded-lg border border-amber-500/50 bg-amber-500/10 p-2.5 text-xs"
			role="status"
		>
			<TriangleAlert class="mt-0.5 size-3.5 shrink-0" />
			<span>
				{value} isn’t here, so this text is shown in another font. Add its file to get it back.
			</span>
		</p>
	{/if}

	<div class="grid grid-cols-2 gap-2">
		<Button
			variant="outline"
			size="sm"
			class="px-2 text-xs"
			onclick={() => input.click()}
			disabled={busy !== null}
			title="Add .ttf or .otf files"
		>
			{#if busy === 'adding'}<Loader2 class="animate-spin" />Adding...{:else}<Plus />Add Fonts{/if}
		</Button>
		<Button
			variant="outline"
			size="sm"
			class="px-2 text-xs"
			onclick={listSystemFonts}
			disabled={busy !== null || fonts.system.length > 0}
			title="List the fonts installed on this computer"
		>
			{busy === 'listing'
				? 'Loading...'
				: fonts.system.length > 0
					? 'System Fonts Loaded'
					: 'Load System Fonts'}
		</Button>
	</div>
	<input
		bind:this={input}
		type="file"
		accept=".ttf,.otf"
		multiple
		hidden
		onchange={(e) => {
			const files = [...(e.currentTarget.files ?? [])];
			e.currentTarget.value = ''; // so that the same file can be chosen again
			add(files);
		}}
	/>

	<div aria-live="polite" class="flex flex-col gap-1 text-xs empty:hidden">
		{#if added.length > 0}
			<p class="text-ink">Added {added.join(', ')}.</p>
		{/if}
		{#each problems as problem}
			<p class="text-red-700 dark:text-red-400">{problem}</p>
		{/each}
	</div>

	{#if info || fonts.families.includes(value)}
		<div
			class="border-accent/20 bg-accent/5 flex flex-col gap-1.5 rounded-lg border p-3 text-xs shadow-inner"
		>
			{#if info}
				{#each [['Style', info.styleType], ['Purpose', info.purpose], ['Tone', info.tone]] as [label, text]}
					<div class="flex items-center justify-between gap-3">
						<span class="text-muted font-semibold">{label}:</span>
						<span class="text-ink text-right font-medium">{text}</span>
					</div>
				{/each}
			{/if}
			{#if fonts.families.includes(value)}
				<button
					type="button"
					class="text-muted hover:text-ink flex items-center gap-1.5 self-start font-medium"
					onclick={remove}
				>
					<Trash2 class="size-3.5" />Remove this font
				</button>
			{/if}
		</div>
	{/if}
</div>

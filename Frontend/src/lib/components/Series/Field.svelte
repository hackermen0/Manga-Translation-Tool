<script lang="ts">
	import { field } from '$lib/components/Library/field';
	import { seriesState } from '$lib/stores/Series.svelte';

	interface Props {
		label: string;
		/** The object that holds the value, which is part of the open story. */
		of: object;
		name: string;
		placeholder?: string;
		/** More than one makes it a larger box. */
		rows?: number;
		suggestions?: string[];
		/** Called when the user is done, with the text before and after. */
		onchanged?: (before: string, after: string) => void;
	}

	let { label, of, name, placeholder, rows = 1, suggestions, onchanged }: Props = $props();

	const id = $props.id();
	let before = '';
	let value = $derived((of as Record<string, string>)[name]);
	let step = $derived(`${(of as { id?: string }).id} ${name}`);

	function type(e: Event & { currentTarget: HTMLInputElement | HTMLTextAreaElement }) {
		const text = e.currentTarget.value;
		seriesState.edit(step, () => ((of as Record<string, string>)[name] = text));
	}

	const events = {
		onfocus: () => (before = value),
		oninput: type,
		onchange: () => {
			onchanged?.(before, value);
			before = value;
		}
	};
	const look = `${field} text-sm`;
</script>

<label class="block text-sm">
	<span class="text-strong mb-1 block font-semibold">{label}</span>
	{#if rows > 1}
		<textarea
			rows={rows}
			value={value}
			placeholder={placeholder}
			maxlength="5000"
			class="{look} resize-y"
			{...events}
		></textarea>
	{:else}
		<input
			type="text"
			value={value}
			placeholder={placeholder}
			maxlength="300"
			list={suggestions && id}
			class={look}
			{...events}
		/>
	{/if}
	{#if suggestions}
		<datalist id={id}>
			{#each suggestions as suggestion (suggestion)}
				<option value={suggestion}></option>
			{/each}
		</datalist>
	{/if}
</label>

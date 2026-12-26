import { tick } from 'svelte';

/** Puts the cursor in a field with its text selected, so that typing replaces it. */
export function focusAll(node: HTMLInputElement) {
	node.focus();
	tick().then(() => node.select()); // the text is only filled in after this
}

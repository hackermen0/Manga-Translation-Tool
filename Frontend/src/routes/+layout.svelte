<script>
	import '../app.css';
	import { onMount } from 'svelte';
	import { fonts } from '$lib/stores/Fonts.svelte';
	import { modelSetup } from '$lib/stores/ModelSetup.svelte';
	import SetupScreen from '$lib/components/Setup/SetupScreen.svelte';
	import SetupNote from '$lib/components/Setup/SetupNote.svelte';

	let { children } = $props();

	onMount(() => {
		modelSetup.check();
		fonts.load();
	});
</script>

{#if modelSetup.isNeeded && !modelSetup.inBackground}
	<SetupScreen />
{:else}
	{@render children()}
	{#if modelSetup.isNeeded}
		<SetupNote />
	{/if}
{/if}

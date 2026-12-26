<script lang="ts">
	import Plus from '@lucide/svelte/icons/plus';

	interface Props {
		label: string;
		hint: string;
		isHighlighted?: boolean;
		onclick: () => void;
	}

	let { label, hint, isHighlighted = false, onclick }: Props = $props();
</script>

<button
	class="focus-visible:ring-primary ring-offset-surface flex aspect-[5/7] w-full cursor-pointer flex-col items-center justify-center gap-2 rounded-md border-2 border-dashed p-4 text-center transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none
	{isHighlighted
		? 'border-primary bg-accent/40'
		: 'hover:border-primary hover:bg-accent/20 border-line-heavy bg-surface'}"
	onclick={onclick}
>
	<Plus class="text-primary h-7 w-7" />
	<span class="text-primary text-sm font-semibold">{label}</span>
	<span class="text-soft text-xs">{hint}</span>
</button>

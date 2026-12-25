<script lang="ts">
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { Popover } from 'bits-ui';
	import { Button } from '$lib';
	import {
		LEAST_PERCENT,
		LETTERING_PRESETS,
		letteringSize,
		MOST_PERCENT
	} from '$lib/stores/LetteringSize.svelte';
</script>

<Popover.Root>
	<Popover.Trigger>
		{#snippet child({ props })}
			<Button {...props} class="m-0 flex w-full flex-row justify-between" variant="ghost">
				<span>Auto-fit text size: {letteringSize.name}</span>
				<ChevronRight />
			</Button>
		{/snippet}
	</Popover.Trigger>
	<Popover.Portal>
		<Popover.Content
			side="right"
			align="center"
			sideOffset={24}
			class="border-primary-border bg-background-light z-[60] flex w-72 flex-col gap-3 rounded-lg border-2 p-4 text-sm"
		>
			<div role="group" aria-label="Auto-fit text size" class="grid grid-cols-3 gap-2">
				{#each LETTERING_PRESETS as { name, percent } (name)}
					<Button
						size="sm"
						variant={letteringSize.percent === percent ? 'secondary' : 'ghost'}
						aria-pressed={letteringSize.percent === percent}
						onclick={() => letteringSize.set(percent)}
					>
						{name}
					</Button>
				{/each}
			</div>
			<p class="text-muted text-xs">
				Smaller text leaves more space inside the bubbles. This changes all Auto-fit text, also on
				pages you already lettered, but not sizes you set by hand.
			</p>
			<details open={!LETTERING_PRESETS.some(({ name }) => name === letteringSize.name)}>
				<summary class="cursor-pointer text-xs font-semibold">Advanced</summary>
				<label class="mt-3 flex flex-col gap-2 text-xs">
					<span>Exact size, as a share of the largest text that fits</span>
					<span class="flex items-center gap-3">
						<input
							type="range"
							min={LEAST_PERCENT}
							max={MOST_PERCENT}
							step="1"
							value={letteringSize.percent}
							oninput={(e) => letteringSize.set(e.currentTarget.valueAsNumber)}
							class="accent-accent w-full"
						/>
						<span class="text-accent-ink w-10 text-right font-bold">{letteringSize.percent}%</span>
					</span>
				</label>
			</details>
		</Popover.Content>
	</Popover.Portal>
</Popover.Root>

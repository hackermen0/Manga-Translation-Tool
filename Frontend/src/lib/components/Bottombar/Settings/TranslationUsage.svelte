<script lang="ts">
	import { Dialog } from 'bits-ui';
	import { Loader2 } from '@lucide/svelte';
	import { loadUsage, money, type TranslationUsage } from '$lib/stores/TranslationSettings';

	let { open = $bindable(false) }: { open?: boolean } = $props();

	let usage = $state<TranslationUsage | null>(null);
	let failed = $state(false);

	$effect(() => {
		if (!open) return;
		usage = null;
		failed = false;
		loadUsage().then(
			(loaded) => (usage = loaded),
			() => (failed = true)
		);
	});

	const when = (at: string) =>
		new Date(at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
	const details = (entry: TranslationUsage['recent'][number]) =>
		[
			entry.image === undefined ? '' : entry.image ? 'with page image' : 'text only',
			entry.half_price ? 'half price' : ''
		]
			.filter(Boolean)
			.join(', ');
	const count = (n: number, noun: string) => `${n.toLocaleString('en')} ${noun}${n === 1 ? '' : 's'}`;
</script>

<Dialog.Root bind:open>
	<Dialog.Portal>
		<Dialog.Overlay class="fixed inset-0 z-50 bg-black/40" />
		<Dialog.Content
			class="fixed top-1/2 left-1/2 z-50 flex max-h-[90vh] w-[90vw] max-w-2xl -translate-x-1/2 -translate-y-1/2 flex-col gap-6 rounded-lg bg-white p-6 text-sm text-black shadow-lg"
		>
			<div>
				<Dialog.Title class="text-lg font-semibold">Usage and costs</Dialog.Title>
				<Dialog.Description class="text-gray-500">
					What translating has used on this computer. Costs are for paid keys; free keys are not
					charged.
					<a
						class="underline"
						href="https://aistudio.google.com/usage"
						target="_blank"
						rel="noreferrer">Google AI Studio</a
					> shows the exact bill.
				</Dialog.Description>
			</div>

			{#if usage}
				<section class="flex flex-col gap-1">
					<h3 class="font-semibold">This month</h3>
					<p>
						About {money(usage.month.dollars)} for {count(usage.month.tokens, 'token')} in
						{count(usage.month.requests, 'request')}{usage.month.requests_without_price
							? `, not counting the cost of ${usage.month.requests_without_price} with a model whose price isn't known`
							: ''}.
					</p>
				</section>

				<section class="flex min-h-0 flex-col gap-2">
					<h3 class="font-semibold">Latest translations</h3>
					{#if usage.recent.length}
						<div class="border-primary-border min-h-0 overflow-y-auto rounded-lg border">
							<table class="w-full text-left">
								<thead class="sticky top-0 bg-gray-100">
									<tr class="[&>th]:px-3 [&>th]:py-2 [&>th]:font-medium">
										<th>Page</th>
										<th>Model</th>
										<th class="text-right">Texts</th>
										<th class="text-right">Tokens</th>
										<th class="text-right">Cost</th>
									</tr>
								</thead>
								<tbody class="divide-primary-border divide-y">
									{#each usage.recent as entry, i (i)}
										<tr class="align-top [&>td]:px-3 [&>td]:py-2">
											<td>
												<span class="break-words">{entry.chapter}, {entry.page}</span>
												<span class="block text-xs text-gray-500">{when(entry.at)}</span>
											</td>
											<td>
												{entry.model}
												<span class="block text-xs text-gray-500">{details(entry)}</span>
											</td>
											<td class="text-right tabular-nums">
												{entry.texts}
												{#if entry.skipped}
													<span class="block text-xs text-amber-700">{entry.skipped} unanswered</span>
												{/if}
											</td>
											<td class="text-right tabular-nums">{entry.tokens.toLocaleString('en')}</td>
											<td class="text-right tabular-nums">
												{entry.dollars === null ? 'unknown' : money(entry.dollars)}
											</td>
										</tr>
									{/each}
								</tbody>
							</table>
						</div>
						<p class="text-xs text-gray-500">
							Shows the last 100. Key tests count towards the month but are not listed.
						</p>
					{:else}
						<p class="text-gray-500">Pages you translate from now on are listed here.</p>
					{/if}
				</section>
			{:else if failed}
				<p role="status" class="text-red-700">
					The usage could not be loaded. Is the Bubblewright server running?
				</p>
			{:else}
				<Loader2 class="mx-auto h-6 w-6 animate-spin" />
			{/if}

			<div class="flex justify-end">
				<Dialog.Close class="text-primary text-sm font-medium hover:underline">Close</Dialog.Close>
			</div>
		</Dialog.Content>
	</Dialog.Portal>
</Dialog.Root>

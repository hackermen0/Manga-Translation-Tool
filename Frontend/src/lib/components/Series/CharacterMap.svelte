<script lang="ts" module>
	export type Selection = { kind: 'character' | 'relationship'; id: string } | null;
</script>

<script lang="ts">
	import { tick } from 'svelte';
	import Link from '@lucide/svelte/icons/link';
	import Maximize from '@lucide/svelte/icons/maximize';
	import Minus from '@lucide/svelte/icons/minus';
	import Plus from '@lucide/svelte/icons/plus';
	import { Button } from '$lib';
	import { nameOf, relate, type Character, type Story } from '$lib/series/story';
	import { seriesState } from '$lib/stores/Series.svelte';
	import Face from './Face.svelte';

	let { story, selected = $bindable() }: { story: Story; selected: Selection } = $props();

	const RADIUS = 44;
	/** Moving less than this is a click. */
	const STILL_PX = 4;
	const [SMALLEST, LARGEST] = [0.25, 2];

	let frame = $state<HTMLDivElement | null>(null);
	let width = $state(0);
	let height = $state(0);
	/** Where the middle of the map is in the frame, and how large it is drawn. */
	let view = $state({ x: 0, y: 0, scale: 1 });
	let hasFitted = false;

	/** A line being drawn from a character to the pointer. */
	let drawing = $state<{ from: string; x: number; y: number } | null>(null);

	/** How wide a label between two characters can be without covering their faces. */
	const roomFor = (a: Character, b: Character) =>
		Math.max(48, Math.min(180, Math.hypot(a.x - b.x, a.y - b.y) - 2 * RADIUS - 12));

	let byId = $derived(new Map(story.characters.map((c) => [c.id, c])));
	let lines = $derived(
		story.relationships.flatMap((r) => {
			const [a, b] = [byId.get(r.a), byId.get(r.b)];
			return a && b
				? [{ ...r, from: a, to: b, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, room: roomFor(a, b) }]
				: [];
		})
	);

	/** Lines of the chosen character stand out. */
	const isChosen = (line: { id: string; a: string; b: string }) =>
		selected?.id === line.id || selected?.id === line.a || selected?.id === line.b;

	export function fit() {
		if (!width || !height) return;
		const xs = story.characters.map((c) => c.x);
		const ys = story.characters.map((c) => c.y);
		if (xs.length === 0) {
			view = { x: width / 2, y: height / 2, scale: 1 };
			return;
		}
		const [left, right] = [Math.min(...xs) - 110, Math.max(...xs) + 110];
		const [top, bottom] = [Math.min(...ys) - 80, Math.max(...ys) + 110];
		const scale = Math.max(
			SMALLEST,
			Math.min(1.1, width / (right - left), height / (bottom - top))
		);
		view = {
			x: width / 2 - ((left + right) / 2) * scale,
			y: height / 2 - ((top + bottom) / 2) * scale,
			scale
		};
	}

	$effect(() => {
		if (width && height && !hasFitted) {
			hasFitted = true;
			fit();
		}
	});

	/** Brings a character into view if it is outside, for one that was just added. */
	export async function show(id: string) {
		await tick();
		const c = byId.get(id);
		if (!c) return;
		const [x, y] = [view.x + c.x * view.scale, view.y + c.y * view.scale];
		if (x < 60 || y < 60 || x > width - 60 || y > height - 90) fit();
	}

	function zoom(factor: number, x = width / 2, y = height / 2) {
		const scale = Math.max(SMALLEST, Math.min(LARGEST, view.scale * factor));
		const change = scale / view.scale;
		view = { x: x - (x - view.x) * change, y: y - (y - view.y) * change, scale };
	}

	function onMap(e: { clientX: number; clientY: number }) {
		const box = frame!.getBoundingClientRect();
		return {
			x: (e.clientX - box.left - view.x) / view.scale,
			y: (e.clientY - box.top - view.y) / view.scale
		};
	}

	/** Follows the pointer until it is let go. */
	function drag(
		e: PointerEvent,
		moved: (dx: number, dy: number, e: PointerEvent) => void,
		done: (hasMoved: boolean, e: PointerEvent) => void
	) {
		if (e.button !== 0) return;
		const target = e.currentTarget as HTMLElement;
		target.setPointerCapture(e.pointerId);
		let hasMoved = false;
		const stop = new AbortController();
		target.addEventListener(
			'pointermove',
			(now) => {
				const [dx, dy] = [now.clientX - e.clientX, now.clientY - e.clientY];
				hasMoved ||= Math.hypot(dx, dy) > STILL_PX;
				if (hasMoved) moved(dx, dy, now);
			},
			stop
		);
		for (const end of ['pointerup', 'pointercancel'] as const) {
			target.addEventListener(
				end,
				(now) => {
					stop.abort();
					done(hasMoved, now);
				},
				stop
			);
		}
	}

	function dragMap(e: PointerEvent) {
		const start = { ...view };
		drag(
			e,
			(dx, dy) => (view = { ...view, x: start.x + dx, y: start.y + dy }),
			(hasMoved) => {
				if (!hasMoved) selected = null;
			}
		);
	}

	let drags = 0;
	function dragCharacter(e: PointerEvent, character: Character) {
		e.stopPropagation();
		const start = { x: character.x, y: character.y };
		const step = `move ${++drags}`;
		drag(
			e,
			(dx, dy) =>
				seriesState.edit(step, () => {
					character.x = Math.round(start.x + dx / view.scale);
					character.y = Math.round(start.y + dy / view.scale);
				}),
			(hasMoved) => {
				if (!hasMoved) selected = { kind: 'character', id: character.id };
			}
		);
	}

	function drawLine(e: PointerEvent, from: string) {
		e.stopPropagation();
		drag(
			e,
			(_dx, _dy, now) => (drawing = { from, ...onMap(now) }),
			(_, now) => {
				drawing = null;
				const target = document
					.elementFromPoint(now.clientX, now.clientY)
					?.closest<HTMLElement>('[data-character]')?.dataset.character;
				if (!target || target === from) return;
				const line = seriesState.edit(`relate ${from} ${target}`, (s) => relate(s, from, target));
				if (line) selected = { kind: 'relationship', id: line.id };
			}
		);
	}

	const ARROWS: Record<string, [number, number]> = {
		ArrowLeft: [-1, 0],
		ArrowRight: [1, 0],
		ArrowUp: [0, -1],
		ArrowDown: [0, 1]
	};

	function moveByKey(e: KeyboardEvent, character: Character) {
		const way = ARROWS[e.key];
		if (!way) return;
		e.preventDefault();
		seriesState.edit(`move ${character.id}`, () => {
			character.x += way[0] * 20;
			character.y += way[1] * 20;
		});
	}
</script>

<div
	bind:this={frame}
	bind:clientWidth={width}
	bind:clientHeight={height}
	role="group"
	aria-label="Map of characters"
	class="border-line bg-surface relative h-full w-full cursor-grab touch-none overflow-hidden rounded-lg border select-none active:cursor-grabbing"
	onpointerdown={dragMap}
	onwheel={(e) => {
		e.preventDefault();
		const box = frame!.getBoundingClientRect();
		zoom(Math.exp(-e.deltaY / 600), e.clientX - box.left, e.clientY - box.top);
	}}
>
	<div
		class="absolute top-0 left-0 origin-top-left"
		style:transform="translate({view.x}px, {view.y}px) scale({view.scale})"
	>
		<svg class="absolute overflow-visible" width="1" height="1" aria-hidden="true">
			{#each lines as line (line.id)}
				<line
					x1={line.from.x}
					y1={line.from.y}
					x2={line.to.x}
					y2={line.to.y}
					class={isChosen(line) ? 'stroke-accent-ink' : 'stroke-line-heavy'}
					stroke-width={isChosen(line) ? 3 : 2}
				></line>
			{/each}
			{#if drawing}
				{@const from = byId.get(drawing.from)!}
				<line
					x1={from.x}
					y1={from.y}
					x2={drawing.x}
					y2={drawing.y}
					class="stroke-accent-ink"
					stroke-width="3"
					stroke-dasharray="6 6"
				></line>
			{/if}
		</svg>

		{#each story.characters as character (character.id)}
			{@const isSelected = selected?.id === character.id}
			<div
				data-character={character.id}
				class="group/face absolute flex w-44 flex-col items-center"
				style:left="{character.x - 88}px"
				style:top="{character.y - RADIUS}px"
			>
				<div class="relative">
					<button
						class="bg-surface block cursor-pointer rounded-full ring-2 transition-shadow focus-visible:outline-none {isSelected
							? 'ring-accent-ink ring-4'
							: 'ring-line-heavy hover:ring-accent focus-visible:ring-primary hover:ring-4 focus-visible:ring-4'}"
						title={nameOf(character)}
						aria-pressed={isSelected}
						onpointerdown={(e) => dragCharacter(e, character)}
						onclick={(e) => {
							// The pointer is handled above; this is Enter or the space bar
							if (e.detail === 0) selected = { kind: 'character', id: character.id };
						}}
						onkeydown={(e) => moveByKey(e, character)}
					>
						<Face character={character} class="h-[88px] w-[88px] text-2xl" />
					</button>
					{#if story.characters.length > 1}
						<span
							role="presentation"
							title="Drag to another character to connect them"
							class="bg-primary text-primary-foreground absolute -right-1 bottom-0 flex h-7 w-7 cursor-crosshair items-center justify-center rounded-full opacity-0 shadow group-hover/face:opacity-100 {isSelected
								? 'opacity-100'
								: ''}"
							onpointerdown={(e) => drawLine(e, character.id)}
						>
							<Link class="h-3.5 w-3.5" />
						</span>
					{/if}
				</div>
				<span
					class="bg-surface/85 mt-1.5 max-w-full truncate rounded px-1.5 text-sm font-semibold {character.en ||
					character.ja
						? 'text-ink'
						: 'text-muted italic'}"
				>
					{nameOf(character)}
				</span>
				{#if character.role}
					<span class="bg-surface/85 text-soft max-w-full truncate rounded px-1.5 text-xs">
						{character.role}
					</span>
				{/if}
			</div>
		{/each}

		{#each lines as line (line.id)}
			<button
				class="absolute -translate-x-1/2 -translate-y-1/2 cursor-pointer truncate rounded-full border px-2.5 py-0.5 text-xs focus-visible:outline-none {selected?.id ===
				line.id
					? 'bg-primary text-primary-foreground border-primary'
					: 'bg-surface text-strong border-line-heavy hover:border-primary focus-visible:border-primary'}"
				style:left="{line.x}px"
				style:top="{line.y}px"
				style:max-width="{line.room}px"
				title={`${nameOf(line.from)} and ${nameOf(line.to)}${line.label ? `: ${line.label}` : ''}`}
				onpointerdown={(e) => e.stopPropagation()}
				onclick={() => (selected = { kind: 'relationship', id: line.id })}
			>
				{line.label || 'How are they related?'}
			</button>
		{/each}
	</div>

	<div
		role="presentation"
		class="border-line bg-surface absolute bottom-3 left-3 flex cursor-default rounded-md border shadow-sm"
		onpointerdown={(e) => e.stopPropagation()}
	>
		<Button
			variant="ghost"
			size="icon"
			class="h-8 w-8"
			title="Zoom out"
			icon={Minus}
			onclick={() => zoom(1 / 1.25)}
		/>
		<Button
			variant="ghost"
			size="icon"
			class="h-8 w-8"
			title="Zoom in"
			icon={Plus}
			onclick={() => zoom(1.25)}
		/>
		<Button
			variant="ghost"
			size="icon"
			class="h-8 w-8"
			title="Show everyone"
			icon={Maximize}
			onclick={fit}
		/>
	</div>
</div>

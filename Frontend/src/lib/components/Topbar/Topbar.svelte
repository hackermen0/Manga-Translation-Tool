<script lang="ts">
	import { Button, Open, historyManager } from '$lib';
	import { editorState } from '$lib/stores/Editor.svelte';
	import { Separator } from 'bits-ui';
	import Languages from '@lucide/svelte/icons/languages';
	import Paintbrush from '@lucide/svelte/icons/paintbrush';
	import Type from '@lucide/svelte/icons/type';
	import CheckCircle from '@lucide/svelte/icons/check-circle';
	import Save from '@lucide/svelte/icons/save';
	import FolderOpen from '@lucide/svelte/icons/folder-open';
	import Undo from '@lucide/svelte/icons/undo';
	import Redo from '@lucide/svelte/icons/redo';
	import Rocket from '@lucide/svelte/icons/rocket';
	import ScanText from '@lucide/svelte/icons/scan-text';
	import Loader2 from '@lucide/svelte/icons/loader-2';

	const sections = [
		{ id: 'detection', name: 'Detection', icon: ScanText },
		{ id: 'translation', name: 'Translation', icon: Languages },
		{ id: 'redrawing', name: 'Redrawing', icon: Paintbrush },
		{ id: 'typesetting', name: 'Typesetting', icon: Type },
		{ id: 'quality', name: 'Quality Checking', icon: CheckCircle }
	];

	let isExportingAll = $state(false);

	async function handleExportAll() {
		if (!editorState.exportAllHandler) {
			alert('Export functionality is not ready yet. Please ensure the canvas has loaded the page.');
			return;
		}
		isExportingAll = true;
		try {
			await editorState.exportAllHandler();
		} catch (error) {
			console.error('Export all failed:', error);
			alert('Failed to export all pages: ' + (error instanceof Error ? error.message : String(error)));
		} finally {
			isExportingAll = false;
		}
	}
</script>

<div class="bg-surface px-4 py-2">
	<div class="flex items-center justify-between">
		<div class="flex items-center space-x-4">
			<div class="flex items-center space-x-2">
				<Open buttonName="Open" variant="ghost" size="sm" icon={FolderOpen}/>
				<Button variant="ghost" size="sm" icon={Save}>Save</Button>
				<Button
					variant="ghost"
					size="sm"
					onclick={handleExportAll}
					disabled={isExportingAll}
				>
					{#if isExportingAll}
						<Loader2 class="h-4 w-4 animate-spin shrink-0" />
						Exporting...
					{:else}
						<Rocket class="h-4 w-4 shrink-0" />
						Export
					{/if}
				</Button>
			</div>

			<Separator.Root orientation="vertical" class="h-6 w-px shrink-0 bg-control" />

			<div class="flex items-center space-x-1">
				<Button
					variant="ghost"
					size="sm"
					icon={Undo}
					onclick={() => historyManager.undo()}
					disabled={!historyManager.canUndo}
					title="Undo (Ctrl+Z)"
				/>
				<Button
					variant="ghost"
					size="sm"
					icon={Redo}
					onclick={() => historyManager.redo()}
					disabled={!historyManager.canRedo}
					title="Redo (Ctrl+Y)"
				/>
			</div>

			<Separator.Root orientation="vertical" class="h-6 w-px shrink-0 bg-control" />

			<div class="flex items-center space-x-1">
				{#each sections as section}
					<Button
						variant={editorState.activeSession === section.id ? 'default' : 'ghost'}
						size="sm"
						onclick={() => editorState.setActiveSession(section.id)}
						class="flex items-center space-x-2"
						icon={section.icon}
					>
						{section.name}
					</Button>
				{/each}
			</div>
		</div>

		<div class="flex items-center space-x-3">
			{#if editorState.workspaceName}
				<a
					href={`/series?id=${editorState.series?.id}`}
					title={`${editorState.series?.name}: ${editorState.workspaceName}`}
					class="text-xs font-semibold text-primary bg-primary/10 border border-primary/20 px-2.5 py-1 rounded-full max-w-72 truncate hover:bg-primary/20"
				>
					{editorState.series?.name === editorState.workspaceName
						? editorState.workspaceName
						: `${editorState.series?.name}: ${editorState.workspaceName}`}
				</a>
			{/if}
			<a href="/" title="Back to the start screen" class="text-sm font-medium text-strong hover:underline">Bubblewright</a>
		</div>
	</div>
</div>
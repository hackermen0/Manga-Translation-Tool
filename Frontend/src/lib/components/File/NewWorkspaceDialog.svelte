<script lang="ts">
	import { Button } from '$lib';
	import { editorState } from '$lib/stores/Editor.svelte';
	import { apiCreateWorkspace } from '$lib/stores/EditorApi';
	import Loader2 from '@lucide/svelte/icons/loader-2';

	interface Props {
		/** Pages for the new workspace. The dialog is open while this is not empty. */
		files: File[];
		/** Called once the workspace exists and is loaded into the editor state. */
		oncreated?: () => void;
	}

	let { files = $bindable(), oncreated }: Props = $props();

	let name = $state('');
	let isCreating = $state(false);
	let error = $state('');

	function close() {
		files = [];
		name = '';
		error = '';
	}

	async function create() {
		if (!name.trim() || isCreating) return;

		isCreating = true;
		error = '';
		try {
			editorState.initWorkspace(await apiCreateWorkspace(name.trim(), files));
			close();
			oncreated?.();
		} catch (err) {
			console.error('Failed to create workspace:', err);
			error = 'The pages could not be uploaded. Check that the server is running, then try again.';
		} finally {
			isCreating = false;
		}
	}

	function focusInput(node: HTMLInputElement) {
		node.focus();
	}
</script>

<svelte:window
	onkeydown={(e) => {
		if (e.key === 'Escape' && files.length > 0 && !isCreating) close();
	}}
/>

{#if files.length > 0}
	<div class="fixed inset-0 z-[100] flex items-center justify-center bg-black/50">
		<div
			role="dialog"
			aria-modal="true"
			aria-labelledby="new-workspace-title"
			class="w-[90vw] max-w-md rounded-2xl border border-line-soft bg-surface p-6 text-ink shadow-2xl"
		>
			<h3 id="new-workspace-title" class="mb-2 text-lg font-bold text-ink">
				Name your workspace
			</h3>
			<p class="mb-4 text-sm text-muted">
				It will be created with the {files.length} selected {files.length === 1 ? 'page' : 'pages'}.
			</p>

			<input
				use:focusInput
				type="text"
				aria-label="Workspace name"
				bind:value={name}
				placeholder="e.g., Chapter 1"
				class="focus:ring-primary w-full rounded-xl border border-line-strong bg-surface px-3 py-2.5 text-ink focus:ring-2 focus:outline-none"
				onkeydown={(e) => {
					if (e.key === 'Enter') create();
				}}
				disabled={isCreating}
			/>
			{#if error}
				<p role="alert" class="mt-2 text-sm text-danger">{error}</p>
			{/if}

			<div class="mt-5 flex justify-end gap-3">
				<Button variant="outline" size="sm" onclick={close} disabled={isCreating}>Cancel</Button>
				<Button size="sm" onclick={create} disabled={!name.trim() || isCreating}>
					{#if isCreating}
						<Loader2 class="animate-spin" />
						Creating...
					{:else}
						Create
					{/if}
				</Button>
			</div>
		</div>
	</div>
{/if}

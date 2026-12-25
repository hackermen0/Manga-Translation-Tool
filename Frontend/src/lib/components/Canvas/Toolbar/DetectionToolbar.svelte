<script lang="ts">
    import PenTool from '@lucide/svelte/icons/pen-tool';
    import Move from '@lucide/svelte/icons/move';
    import MousePointer2 from '@lucide/svelte/icons/mouse-pointer-2';
    import Trash2 from '@lucide/svelte/icons/trash-2';
    import { editorState } from '$lib/stores/Editor.svelte';
</script>

{#if editorState.activeSession === 'detection'}
    <div class="absolute bottom-6 left-1/2 -translate-x-1/2 bg-surface px-3 py-2 rounded-xl shadow-2xl border border-line flex flex-row gap-2 z-50 transition-all">
        
        <button 
            onclick={() => editorState.setDetectionTool('edit')}
            class="p-2 rounded-lg transition-colors {editorState.activeDetectionTool === 'edit' ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well'}"
            title="Edit Points (double-click the outline to add a point, right-click a point to delete it)"
        >
            <MousePointer2 class="w-5 h-5" />
        </button>

        <button 
            onclick={() => editorState.setDetectionTool('drag')}
            class="p-2 rounded-lg transition-colors {editorState.activeDetectionTool === 'drag' ? 'bg-accent/15 text-accent-ink' : 'text-muted hover:bg-well'}"
            title="Move Bubble"
        >
            <Move class="w-5 h-5" />
        </button>

        <button 
            onclick={() => editorState.setDetectionTool('create')}
            class="flex items-center gap-2 p-2 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors {editorState.activeDetectionTool === 'create' ? 'bg-ok-tint text-ok' : 'text-muted hover:bg-well'}"
            title="Draw a speech bubble (double-click to close)"
        >
            <PenTool class="w-5 h-5 text-ok" />
            Bubble
        </button>

        <button 
            onclick={() => editorState.setDetectionTool('create-sfx')}
            class="flex items-center gap-2 p-2 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors {editorState.activeDetectionTool === 'create-sfx' ? 'bg-info-tint text-info' : 'text-muted hover:bg-well'}"
            title="Draw around a sound effect or other text outside bubbles (double-click to close)"
        >
            <PenTool class="w-5 h-5 text-info" />
            SFX / Text
        </button>

        <div class="w-px h-6 bg-control-strong my-auto mx-1"></div>

        <button 
            onclick={() => editorState.setDetectionTool('delete')}
            class="p-2 rounded-lg transition-colors {editorState.activeDetectionTool === 'delete' ? 'bg-danger-tint text-danger' : 'text-muted hover:bg-danger-soft hover:text-danger'}"
            title="Delete Bubble"
        >
            <Trash2 class="w-5 h-5" />
        </button>
        
    </div>
{/if}
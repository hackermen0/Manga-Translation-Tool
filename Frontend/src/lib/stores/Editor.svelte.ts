import { layerStateManager } from './LayerStateManager.svelte';
import { imageState } from './Image.svelte';
import { historyManager } from './History.svelte';
import {
    type Point,
    type TypesetStyle,
    DEFAULT_TYPESET_STYLE,
    type MangaBubble,
    type RedrawingStroke,
    type MangaPage
} from './EditorTypes';
import {
    apiReorderPages,
    apiDeletePage,
    ModelsNotReady,
    apiDetectBubbles,
    apiDetectSFX,
    apiRunOcr,
    apiRunTranslation,
    apiEndTranslationWait,
    apiLoadWorkspace,
    apiSaveBubbles,
    apiSaveRedrawingStrokes,
    apiRunInpainting,
    apiRunSFXInpainting,
    apiSaveTypesetting,
    apiMeasureSfx
} from './EditorApi';
import { addPoint, removePoint } from '$lib/export/outline';
import { matchedTypeset } from '$lib/sfx/style';

class EditorState {
    activeSession = $state('detection');

    qcMode = $state<'onion' | 'split'>('onion');
    qcBlendValue = $state<number>(50);
    qcSplitPercentage = $state<number>(50);
    qcHighlightInpaint = $state<boolean>(false);
    exportHandler = $state<(() => Promise<void>) | null>(null);
    exportAllHandler = $state<(() => Promise<void>) | null>(null);

    workspaceId = $state<string | null>(null);
    workspaceName = $state<string | null>(null);
    /** The series that the open chapter is in. */
    series = $state<{ id: string; name: string } | null>(null);
    activePageId = $state<string | null>(null);
    activeBubbleId = $state<number | null>(null);
    isProcessing = $state<boolean>(false);
    isOcrProcessing = $state<boolean>(false);
    isTranslating = $state<boolean>(false);
    /** The translation that is running, once it takes longer than usual. */
    translationWait = $state<{ page: MangaPage; since: number; halfPrice: boolean } | null>(null);
    isMatchingSfx = $state<boolean>(false);
    pages = $state<MangaPage[]>([]);

    activeDetectionTool = $state<'edit' | 'drag' | 'create' | 'create-sfx' | 'delete'>('edit');
    activeRedrawingTool = $state<'pan' | 'eraser' | 'restore' | 'heal' | 'clone'>('pan');
    healBrushHardness = $state(0.75);
    healSourceMode = $state<'auto' | 'manual'>('auto');
    healSourceAnchor = $state<{ x: number; y: number } | null>(null);
    activeTypesettingTool = $state<'select' | 'drag' | 'text' | 'edit' | 'delete'>('select');
    brushSize = $state(20);
    brushColor = $state('#ffffff');

    cloneSource = $state<{ x: number; y: number } | null>(null);
    initialCloneSource = $state<{ x: number; y: number } | null>(null);
    cloneDelta = $state<{ x: number; y: number } | null>(null);
    cloneAligned = $state<boolean>(true);
    isAltPressed = $state<boolean>(false);

    constructor() {
        if (typeof window !== 'undefined') {
            window.addEventListener('keydown', (e) => {
                if (e.key === 'Alt') {
                    if (this.activeSession === 'redrawing' && this.activeRedrawingTool === 'clone') {
                        e.preventDefault();
                    }
                    this.isAltPressed = true;
                }
            });
            window.addEventListener('keyup', (e) => {
                if (e.key === 'Alt') {
                    if (this.activeSession === 'redrawing' && this.activeRedrawingTool === 'clone') {
                        e.preventDefault();
                    }
                    this.isAltPressed = false;
                }
            });
            window.addEventListener('blur', () => {
                this.isAltPressed = false;
            });
        }
    }

    setDetectionTool(tool: 'edit' | 'drag' | 'create' | 'create-sfx' | 'delete') {
        this.activeDetectionTool = tool;
    }

    setRedrawingTool(tool: 'pan' | 'eraser' | 'restore' | 'heal' | 'clone') {
        this.activeRedrawingTool = tool;
        if (tool !== 'heal') {
            this.healSourceAnchor = null;
            this.healSourceMode = 'auto';
        }
        if (tool !== 'clone') {
            this.cloneSource = null;
            this.initialCloneSource = null;
            this.cloneDelta = null;
        }
    }

    setTypesettingTool(tool: 'select' | 'drag' | 'text' | 'edit' | 'delete') {
        this.activeTypesettingTool = tool;
    }

    setBrushSize(size: number) {
        this.brushSize = size;
    }

    get activePage(): MangaPage | undefined {
        return this.pages.find(p => p.pageId === this.activePageId);
    }

    setActiveSession(section: string) {
        this.activeSession = section;
    }

    initWorkspace(workspaceData: {
        workspace_id: string;
        name?: string;
        series_id: string;
        series_name: string;
        pages: any[];
    }) {
        this.activePageId = null;
        this.activeBubbleId = null;
        layerStateManager.reset();
        imageState.reset();
        historyManager.clear();

        this.workspaceId = workspaceData.workspace_id;
        this.workspaceName = workspaceData.name || workspaceData.workspace_id;
        this.series = { id: workspaceData.series_id, name: workspaceData.series_name };

        if (typeof window !== 'undefined') {
            localStorage.setItem('active_manga_workspace_id', this.workspaceId);
        }

        this.pages = workspaceData.pages.map((rawPage: any) => ({
            pageId: String(Number(rawPage.page_id.replace("page_", ""))),
            originalFilename: rawPage.original_filename,
            originalUrl: rawPage.original_url,
            inpaintedUrl: rawPage.inpainted_url,
            bubbles: rawPage.bubbles || [],
            detected: rawPage.detected ?? (rawPage.bubbles && rawPage.bubbles.length > 0),
            redrawingStrokes: rawPage.redrawingStrokes || [],
            layers: [],
            selectedLayerId: null
        }));

        if (this.pages.length > 0) {
            this.setActivePage(this.pages[0].pageId);
        }
    }

    /** Gets the open chapter from the server again if it was changed somewhere else. */
    async reloadIfOpen(workspaceIds: string[]) {
        const open = this.workspaceId;
        if (!open || !workspaceIds.includes(open)) return;
        const page = this.activePageId;
        this.initWorkspace(await apiLoadWorkspace(open));
        if (page) this.setActivePage(page);
    }

    /** For chapters that are deleted: closes the open one if it is among them. */
    forgetChapters(workspaceIds: string[]) {
        // After a reload, the last open chapter is only remembered in the browser
        const open = this.workspaceId ?? localStorage.getItem('active_manga_workspace_id');
        if (!open || !workspaceIds.includes(open)) return;
        this.workspaceId = null;
        this.workspaceName = null;
        this.series = null;
        this.pages = [];
        this.activePageId = null;
        this.activeBubbleId = null;
        layerStateManager.reset();
        imageState.reset();
        historyManager.clear();
        localStorage.removeItem('active_manga_workspace_id');
    }

    setActivePage(pageId: string) {
        if (this.activePageId === pageId) return;

        if (this.activePageId) {
            layerStateManager.saveCurrentPage(this.activePageId);
        }

        this.activePageId = pageId;

        const page = this.pages.find(p => p.pageId === pageId);
        if (page && page.bubbles && page.bubbles.length > 0) {
            this.activeBubbleId = page.bubbles[0].id;
        } else {
            this.activeBubbleId = null;
        }

        layerStateManager.loadPage(pageId);
    }

    async reorderPages(fromIndex: number, toIndex: number) {
        if (fromIndex === toIndex) return;

        const newPages = [...this.pages];
        const [movedPage] = newPages.splice(fromIndex, 1);
        newPages.splice(toIndex, 0, movedPage);

        this.pages = newPages;

        if (this.workspaceId) {
            try {
                const newOrderIds = this.pages.map(p => p.pageId);
                await apiReorderPages(this.workspaceId, newOrderIds);
            } catch (err) {
                console.error("Failed to save new page order to server:", err);
            }
        }
    }

    async deletePage(pageId: string) {
        if (!this.workspaceId) return;
        try {
            const data = await apiDeletePage(this.workspaceId, pageId);
            if (data.status === 'success') {
                const index = this.pages.findIndex(p => p.pageId === pageId);
                if (index !== -1) {
                    this.pages.splice(index, 1);
                    layerStateManager.deletePage(pageId);

                    // If the deleted page was active, activate another page
                    if (this.activePageId === pageId) {
                        if (this.pages.length > 0) {
                            const nextActiveIndex = Math.min(index, this.pages.length - 1);
                            this.setActivePage(this.pages[nextActiveIndex].pageId);
                        } else {
                            this.activePageId = null;
                            this.activeBubbleId = null;
                            layerStateManager.loadPage(""); // Clear active layers
                        }
                    }
                }
            }
        } catch (error) {
            console.error("Delete page failed:", error);
            alert("Failed to delete page. Is your FastAPI server running?");
        }
    }

    loadDummyBubbles() {
        const page = this.activePage;
        if (!page) return;

        page.bubbles = [
            {
                id: 1,
                points: [
                    { x: 150, y: 100 }, { x: 350, y: 100 },
                    { x: 400, y: 200 }, { x: 350, y: 300 },
                    { x: 200, y: 350 }, { x: 150, y: 300 },
                    { x: 100, y: 200 }
                ],
                ja_text: "テスト",
                en_text: "Test bubble",
                is_sfx: false
            }
        ];
    }

    async detectBubbles() {
        // Kept for the whole request: another page may be open when it returns.
        const page = this.activePage;
        if (!this.workspaceId || !page) return;
        historyManager.recordState(page.pageId);

        this.isProcessing = true;

        try {
            const data = await apiDetectBubbles(this.workspaceId, page.pageId);
            if (data.status === 'success') {
                page.bubbles = data.bubbles;
                page.detected = true;
                if (page.pageId === this.activePageId) {
                    this.activeBubbleId = page.bubbles[0]?.id ?? null;
                }
            }
        } catch (error) {
            console.error("Speech bubble detection failed:", error);
            alert(error instanceof ModelsNotReady ? error.message : "Failed to run AI detection. Is your FastAPI server running?");
        } finally {
            this.isProcessing = false;
        }
    }

    async detectSFX() {
        // Kept for the whole request: another page may be open when it returns.
        const page = this.activePage;
        if (!this.workspaceId || !page) return;
        historyManager.recordState(page.pageId);

        this.isProcessing = true;

        try {
            const data = await apiDetectSFX(this.workspaceId, page.pageId);
            if (data.status === 'success') {
                page.bubbles = data.bubbles;
                page.detected = true;
                if (page.pageId === this.activePageId) {
                    this.activeBubbleId = page.bubbles[0]?.id ?? null;
                }
            }
        } catch (error) {
            console.error("SFX detection failed:", error);
            alert(error instanceof ModelsNotReady ? error.message : "Failed to run AI SFX detection. Is your FastAPI server running?");
        } finally {
            this.isProcessing = false;
        }
    }

    async runOcr() {
        // Kept for the whole request: another page may be open when it returns.
        const page = this.activePage;
        if (!this.workspaceId || !page) return;
        historyManager.recordState(page.pageId);

        this.isOcrProcessing = true;

        try {
            const data = await apiRunOcr(this.workspaceId, page.pageId);
            if (data.status === 'success') {
                page.bubbles = data.bubbles;
                if (page.pageId === this.activePageId && this.activeBubbleId === null) {
                    this.activeBubbleId = page.bubbles[0]?.id ?? null;
                }

                const hasJaText = data.bubbles?.some((b: any) => b.ja_text?.trim());
                if (hasJaText) {
                    this.isOcrProcessing = false;
                    await this.runTranslation(page);
                    return;
                }
            }
        } catch (error) {
            console.error("Manga OCR failed:", error);
            alert(error instanceof ModelsNotReady ? error.message : "Failed to run Manga OCR. Is your FastAPI server running?");
        } finally {
            this.isOcrProcessing = false;
        }
    }

    /**
     * Translates what is missing, or the whole page `again`, or only one bubble again.
     * Returns true if everything was translated already, so nothing was sent.
     */
    async runTranslation(
        page: MangaPage | undefined = this.activePage,
        options: { again?: boolean; bubble_id?: number } = {}
    ): Promise<boolean> {
        if (!this.workspaceId || !page) return false;
        historyManager.recordState(page.pageId);

        this.isTranslating = true;

        try {
            const data = await apiRunTranslation(
                this.workspaceId,
                page.pageId,
                options,
                ({ seconds, half_price }) => {
                    this.translationWait = {
                        page,
                        since: Date.now() - seconds * 1000,
                        halfPrice: half_price
                    };
                }
            );
            if (data.status === 'success') {
                page.bubbles = data.bubbles;
                return Boolean(data.already) && !data.translated && !data.free && !data.skipped;
            }
        } catch (error) {
            console.error("Translation failed:", error);
            alert(`Translation failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
        } finally {
            this.isTranslating = false;
            this.translationWait = null;
        }
        return false;
    }

    /** Gives up on the running translation, or gets it at full price instead of waiting. */
    async endTranslationWait(how: 'stop' | 'full-price') {
        const wait = this.translationWait;
        if (!this.workspaceId || !wait) return;
        try {
            await apiEndTranslationWait(this.workspaceId, wait.page.pageId, how);
            if (how === 'full-price' && this.translationWait) this.translationWait.halfPrice = false;
        } catch (error) {
            console.error('Could not end the wait for a translation:', error);
            alert('That did not reach the server. Is it still running?');
        }
    }

    async saveBubbles() {
        if (!this.workspaceId || !this.activePageId || !this.activePage) return;
        try {
            this.activePage.detected = true;
            await apiSaveBubbles(this.workspaceId, this.activePageId, this.activePage.bubbles);
        } catch (e) {
            console.error("Failed to save bubble layout to server", e);
        }
    }

    async saveRedrawingStrokes() {
        if (!this.workspaceId || !this.activePageId || !this.activePage) return;
        try {
            await apiSaveRedrawingStrokes(this.workspaceId, this.activePageId, this.activePage.redrawingStrokes);
        } catch (e) {
            console.error("Failed to save redrawing strokes to server", e);
        }
    }

    async runInpainting(borderErosion: number = 2) {
        // Kept for the whole request: another page may be open when it returns.
        const page = this.activePage;
        if (!this.workspaceId || !page) return;
        historyManager.recordState(page.pageId);

        this.isProcessing = true;

        try {
            const data = await apiRunInpainting(this.workspaceId, page.pageId, page.bubbles, borderErosion);
            if (data.status === 'success') {
                page.inpaintedUrl = data.inpainted_url + "?t=" + Date.now();
            }
        } catch (error) {
            console.error("Inpainting failed:", error);
            alert(error instanceof ModelsNotReady ? error.message : "Failed to run inpainting. Is your FastAPI server running?");
        } finally {
            this.isProcessing = false;
        }
    }

    async runSFXInpainting(borderErosion: number = 2) {
        // Kept for the whole request: another page may be open when it returns.
        const page = this.activePage;
        if (!this.workspaceId || !page) return;
        historyManager.recordState(page.pageId);

        this.isProcessing = true;

        try {
            const data = await apiRunSFXInpainting(this.workspaceId, page.pageId, page.bubbles, borderErosion);
            if (data.status === 'success') {
                page.inpaintedUrl = data.inpainted_url + "?t=" + Date.now();
                // Found by the server when the page had no sound effects marked yet.
                page.bubbles.push(...(data.found_sfx ?? []));
                if (!page.bubbles.some((b) => b.is_sfx)) {
                    alert("No sound effects were found on this page. To clear some anyway, draw around it with the SFX / Text pen in the Detection tab, then use Auto Clear SFX again.");
                }
            }
        } catch (error) {
            console.error("SFX Inpainting failed:", error);
            alert(error instanceof ModelsNotReady ? error.message : "Failed to run SFX inpainting. Is your FastAPI server running?");
        } finally {
            this.isProcessing = false;
        }
    }

    initializeTypesetStyles() {
        const page = this.activePage;
        if (!page) return;

        for (const bubble of page.bubbles) {
            if (!bubble.typeset) {
                bubble.typeset = { ...DEFAULT_TYPESET_STYLE };
            }
        }
    }

    /**
     * Letters sound effects in the style of the original. Those that turn out to be
     * captions get plain text, unless `asked` says the user wants this one lettered.
     */
    async matchSfx(ids: number[], asked: boolean = false) {
        // Kept for the whole request: another page may be open when it returns.
        const page = this.activePage;
        if (!this.workspaceId || !page || this.isMatchingSfx) return;
        const workspaceId = this.workspaceId;
        this.isMatchingSfx = true;

        try {
            const bubbles = page.bubbles.filter((b) => ids.includes(b.id));
            const measured = await apiMeasureSfx(workspaceId, page.pageId, bubbles);
            historyManager.recordState(page.pageId);
            for (const result of measured) {
                const bubble = page.bubbles.find((b) => b.id === result.id);
                if (bubble) bubble.typeset = matchedTypeset(bubble, result, asked);
            }
            await apiSaveTypesetting(workspaceId, page.pageId, page.bubbles);
        } catch (error) {
            console.error("Matching sound effects failed:", error);
            alert("Failed to match the sound effects. Is your FastAPI server running?");
        } finally {
            this.isMatchingSfx = false;
        }
    }

    /** Takes a point out of a bubble's outline, unless it needs them all. */
    deletePoint(bubble: MangaBubble, index: number) {
        this.changeOutline(bubble, () => removePoint(bubble, index));
    }

    /** Adds a point to a bubble's outline, if it passes within `reach` of this place. */
    addPoint(bubble: MangaBubble, at: Point, reach: number) {
        this.changeOutline(bubble, () => addPoint(bubble, at, reach));
    }

    private changeOutline(bubble: MangaBubble, change: () => boolean) {
        if (!this.activePageId) return;
        const before = historyManager.captureSnapshot(this.activePageId);
        if (!before || !change()) return;
        historyManager.recordSnapshotChange(this.activePageId, before);
        this.saveBubbles();
        if (bubble.typeset) this.saveTypesetting();
    }

    /** Says whether a region is a sound effect; if not, it goes back to plain text. */
    markAsSfx(id: number, isSfx: boolean) {
        const page = this.activePage;
        const bubble = page?.bubbles.find((b) => b.id === id);
        if (!page || !bubble) return;
        historyManager.recordState(page.pageId);
        bubble.is_sfx = isSfx;
        if (!isSfx && bubble.typeset) bubble.typeset.sfx = null;
        this.saveBubbles();
    }

    async saveTypesetting() {
        if (!this.workspaceId || !this.activePageId || !this.activePage) return;
        try {
            await apiSaveTypesetting(this.workspaceId, this.activePageId, this.activePage.bubbles);
        } catch (e) {
            console.error("Failed to save typesetting data to server", e);
        }
    }
}

export const editorState = new EditorState();
export * from './EditorTypes';
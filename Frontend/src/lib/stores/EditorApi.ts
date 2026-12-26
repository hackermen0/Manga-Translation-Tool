import type { Language } from '$lib/components/Library/languages';
import { BACKEND_URL } from '$lib/config';
import type { GlossaryTerm, MangaBubble, RedrawingStroke } from './EditorTypes';
import type { MeasuredSfx } from '$lib/sfx/style';
import { modelSetup } from './ModelSetup.svelte';

/** The server is still downloading a model. The message is meant for the user. */
export class ModelsNotReady extends Error {}

async function failure(response: Response): Promise<Error> {
    if (response.status !== 503) return new Error(`Server responded with status ${response.status}`);
    // Models can also go missing while the app is open, so make sure the progress is shown.
    modelSetup.inBackground = true;
    modelSetup.check();
    return new ModelsNotReady((await response.json().catch(() => ({}))).detail);
}


/** A saved chapter. The server calls it a workspace. */
export interface ChapterMetadata {
    workspace_id: string;
    series_id: string;
    name: string;
    pages_count: number;
    cover_url: string | null;
    /** Unix timestamp in seconds. */
    updated_at: number;
}

export interface SeriesMetadata {
    series_id: string;
    name: string;
    /** What the raw pages are in. */
    language: Language;
    /** In reading order. */
    chapters: ChapterMetadata[];
    /** When a chapter was last edited, as a Unix timestamp in seconds. */
    updated_at: number;
}

/**
 * Lists the series with their chapters, most recently edited first.
 */
export async function apiListSeries(): Promise<SeriesMetadata[]> {
    const response = await fetch(`${BACKEND_URL}/api/series`);
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return (await response.json()).series ?? [];
}

async function change(
    path: string,
    method: 'POST' | 'PATCH' | 'DELETE',
    body?: object
): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/${path}`, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: body && JSON.stringify(body)
    });
    if (!response.ok) {
        const { detail } = await response.json().catch(() => ({}));
        const error = new Error(detail || `Server responded with status ${response.status}`);
        // The server says why, in words meant for the user
        if (response.status === 409) error.name = 'Refused';
        throw error;
    }
    return response.json();
}

type SeriesValues = Pick<SeriesMetadata, 'name' | 'language'>;

/** Makes a series without chapters and returns its id. */
export const apiCreateSeries = async (values: SeriesValues): Promise<string> =>
    (await change('series', 'POST', values)).series.series_id;

export const apiUpdateSeries = (seriesId: string, values: SeriesValues) =>
    change(`series/${seriesId}`, 'PATCH', values);

/** Deletes a series with its chapters. `chapters` is how many the user agreed to delete. */
export const apiDeleteSeries = (seriesId: string, chapters: number) =>
    change(`series/${seriesId}?chapters=${chapters}`, 'DELETE');

/** Renames a chapter or moves it to another series. */
export const apiUpdateChapter = (
    workspaceId: string,
    changes: { name?: string; series_id?: string }
) => change(`workspace/${workspaceId}`, 'PATCH', changes);

export const apiDeleteChapter = (workspaceId: string) =>
    change(`workspace/${workspaceId}`, 'DELETE');

/**
 * Loads a saved chapter, ready for `editorState.initWorkspace`.
 */
export async function apiLoadWorkspace(workspaceId: string): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}`);
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return (await response.json()).workspace;
}

/**
 * Creates a chapter from a set of page images, in a series that exists.
 */
export async function apiCreateWorkspace(
    name: string,
    files: File[],
    seriesId: string
): Promise<any> {
    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));
    formData.append('name', name);
    formData.append('series_id', seriesId);

    const response = await fetch(`${BACKEND_URL}/api/workspace/create`, {
        method: 'POST',
        body: formData
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return (await response.json()).workspace;
}

/**
 * Reorders the pages in a workspace on the backend.
 */
export async function apiReorderPages(workspaceId: string, pageIds: string[]): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/reorder`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_order: pageIds })
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return response.json();
}

/**
 * Deletes a page from the workspace on the backend.
 */
export async function apiDeletePage(workspaceId: string, pageId: string): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}`, {
        method: 'DELETE'
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return response.json();
}

/**
 * Initiates speech bubble detection on the backend.
 */
export async function apiDetectBubbles(workspaceId: string, pageId: string): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/detect`, {
        method: 'POST'
    });
    if (!response.ok) {
        throw await failure(response);
    }
    return response.json();
}

/**
 * Initiates Sound Effects (SFX) and bubble detection on the backend.
 */
export async function apiDetectSFX(workspaceId: string, pageId: string): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/detect-sfx`, {
        method: 'POST'
    });
    if (!response.ok) {
        throw await failure(response);
    }
    return response.json();
}

/**
 * Runs OCR on a target page.
 */
export async function apiRunOcr(workspaceId: string, pageId: string): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/ocr`, {
        method: 'POST'
    });
    if (!response.ok) {
        throw await failure(response);
    }
    return response.json();
}

/** How a translation that is still running is doing. */
export type TranslationProgress = { seconds: number; half_price: boolean };

const translateUrl = (workspaceId: string, pageId: string) =>
    `${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/translate`;

/**
 * Translates what has no translation yet. `again` asks for the whole page and `bubble_id` for
 * one bubble, even if they are translated already. Half-price requests can take minutes, so the
 * server answers "working" now and then, which goes to `onWorking`, until the translation is
 * done or stopped.
 */
export async function apiRunTranslation(
    workspaceId: string,
    pageId: string,
    options: { again?: boolean; bubble_id?: number } = {},
    onWorking?: (progress: TranslationProgress) => void
): Promise<any> {
    const url = translateUrl(workspaceId, pageId);
    let response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(options)
    });
    while (true) {
        if (!response.ok) {
            const errData = await response.json().catch(() => ({}));
            throw new Error(errData.detail || `Server responded with status ${response.status}`);
        }
        const data = await response.json();
        if (data.status !== 'working') return data;
        onWorking?.(data);
        response = await fetch(url);
    }
}

/** Ends the wait for a translation: by giving up, or by paying the full price for this page. */
export async function apiEndTranslationWait(
    workspaceId: string,
    pageId: string,
    how: 'stop' | 'full-price'
): Promise<void> {
    const url = translateUrl(workspaceId, pageId);
    const response =
        how === 'stop'
            ? await fetch(url, { method: 'DELETE' })
            : await fetch(`${url}/full-price`, { method: 'POST' });
    if (!response.ok) throw await failure(response);
}

/**
 * Replaces the workspace's translation glossary.
 */
export async function apiSaveGlossary(workspaceId: string, glossary: GlossaryTerm[]): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/glossary`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ glossary })
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return response.json();
}

/**
 * Saves current manga speech bubble layouts.
 */
export async function apiSaveBubbles(workspaceId: string, pageId: string, bubbles: MangaBubble[]): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/bubbles`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bubbles })
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return response.json();
}

/**
 * Saves redrawing tool brush strokes.
 */
export async function apiSaveRedrawingStrokes(workspaceId: string, pageId: string, strokes: RedrawingStroke[]): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/strokes`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strokes })
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return response.json();
}

/**
 * Runs image inpainting inside speech bubbles on a target page.
 */
export async function apiRunInpainting(workspaceId: string, pageId: string, bubbles: MangaBubble[], borderErosion: number): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/inpaint`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            bubbles,
            border_erosion: borderErosion
        })
    });
    if (!response.ok) {
        throw await failure(response);
    }
    return response.json();
}

/**
 * Runs image inpainting inside SFX text zones on a target page.
 */
export async function apiRunSFXInpainting(workspaceId: string, pageId: string, bubbles: MangaBubble[], borderErosion: number): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/inpaint-sfx`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            bubbles,
            border_erosion: borderErosion
        })
    });
    if (!response.ok) {
        throw await failure(response);
    }
    return response.json();
}

/**
 * Measures how the page's original sound effects are drawn. Saves nothing.
 */
export async function apiMeasureSfx(workspaceId: string, pageId: string, bubbles: MangaBubble[]): Promise<MeasuredSfx[]> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/sfx-style`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bubbles })
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return (await response.json()).styles;
}

/**
 * Saves current typesetting/typeset configuration properties.
 */
export async function apiSaveTypesetting(workspaceId: string, pageId: string, bubbles: MangaBubble[]): Promise<any> {
    const response = await fetch(`${BACKEND_URL}/api/workspace/${workspaceId}/page/${pageId}/typesetting`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bubbles })
    });
    if (!response.ok) {
        throw new Error(`Server responded with status ${response.status}`);
    }
    return response.json();
}

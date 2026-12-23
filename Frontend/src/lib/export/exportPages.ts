/** Saves rendered pages to the user's machine. */
import JSZip from 'jszip';
import type { MangaPage } from '$lib/stores/EditorTypes';
import { renderPageToCanvas, type CompareView } from './renderPage';

function saveAs(url: string, filename: string) {
	const link = document.createElement('a');
	link.href = url;
	link.download = filename;
	document.body.appendChild(link);
	link.click();
	document.body.removeChild(link);
}

export async function exportPage(
	workspaceId: string | null,
	page: MangaPage,
	compare: CompareView
) {
	const canvas = await renderPageToCanvas(workspaceId, page, compare);
	saveAs(canvas.toDataURL('image/png'), `manga_page_${page.pageId}_export.png`);
}

export async function exportPagesAsZip(workspaceId: string | null, pages: MangaPage[]) {
	const zip = new JSZip();
	for (const page of pages) {
		try {
			const canvas = await renderPageToCanvas(workspaceId, page);
			const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'));
			if (blob) {
				const name = page.originalFilename;
				const baseName = name.substring(0, name.lastIndexOf('.')) || name;
				zip.file(`${baseName}_translated.png`, blob);
			}
		} catch (err) {
			console.error(`Failed to export page ${page.pageId}:`, err);
		}
	}

	const url = URL.createObjectURL(await zip.generateAsync({ type: 'blob' }));
	saveAs(url, 'manga_translation_export.zip');
	URL.revokeObjectURL(url);
}

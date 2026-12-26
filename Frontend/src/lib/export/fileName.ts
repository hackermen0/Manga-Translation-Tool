/** Series titles can be whole sentences, and Windows allows only so many characters in a path. */
const LONGEST_TITLE = 80;

/** The name without the characters that file names can't have. */
export function toFileName(name: string): string {
	return name
		.replace(/[\\/:*?"<>|\x00-\x1f]/g, '')
		.replace(/\s+/g, ' ')
		.replace(/^[ .]+|[ .]+$/g, '');
}

/** What an exported chapter is called: "Series - Chapter 2". */
export function chapterFileName(series: string | undefined, chapter: string | null): string {
	const title = toFileName([...toFileName(series ?? '')].slice(0, LONGEST_TITLE).join(''));
	const name = toFileName(chapter ?? '');
	// A chapter without a series of its own has the same name twice.
	const parts = title === name ? [title] : [title, name];
	return parts.filter(Boolean).join(' - ') || 'Manga translation';
}

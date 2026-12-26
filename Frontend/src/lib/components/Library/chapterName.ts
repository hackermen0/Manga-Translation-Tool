/** A name for the next chapter: one more than the highest number used, like "Chapter 3". */
export function nextChapterName(names: string[]): string {
	const numbers = names.map((name) => Number(name.match(/\d+(?!.*\d)/)?.[0] ?? 0));
	return `Chapter ${Math.max(0, ...numbers) + 1}`;
}

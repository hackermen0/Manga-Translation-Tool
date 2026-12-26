import { expect, test } from 'vitest';
import { nextChapterName } from './chapterName';

test('the next chapter follows the highest number so far', () => {
	expect(nextChapterName([])).toBe('Chapter 1');
	expect(nextChapterName(['Chapter 2', 'Chapter 10', 'Extra'])).toBe('Chapter 11');
	expect(nextChapterName(['Vol 3 Ch 12'])).toBe('Chapter 13');
});

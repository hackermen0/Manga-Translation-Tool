import { describe, expect, it } from 'vitest';
import { chapterFileName } from './fileName';

describe('the name of an exported chapter', () => {
	it('has the series and the chapter', () => {
		expect(chapterFileName('Ane no Tomodachi', 'Chapter 2')).toBe('Ane no Tomodachi - Chapter 2');
		expect(chapterFileName('つづら先輩', '第2話')).toBe('つづら先輩 - 第2話');
	});

	it('does not repeat a name, and works when one is missing', () => {
		expect(chapterFileName('Random 3', 'Random 3')).toBe('Random 3');
		expect(chapterFileName(undefined, 'Chapter 1')).toBe('Chapter 1');
		expect(chapterFileName('???', null)).toBe('Manga translation');
	});

	it('leaves out what file names cannot have', () => {
		expect(chapterFileName('Re:Zero / "A"', 'Chapter 1: Why?')).toBe('ReZero A - Chapter 1 Why');
		expect(chapterFileName('Wait...', '../Chapter 1.')).toBe('Wait - Chapter 1');
	});

	it('shortens a long title but keeps the chapter', () => {
		const name = chapterFileName('Long title '.repeat(20), 'Chapter 12');
		expect(name.length).toBeLessThan(100);
		expect(name).toMatch(/ - Chapter 12$/);
	});
});

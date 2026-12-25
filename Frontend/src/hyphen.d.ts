declare module 'hyphen/en-us' {
	const english: {
		/** Puts `hyphenChar` wherever a word may be split. */
		hyphenateSync(text: string, options?: { hyphenChar?: string }): string;
	};
	export default english;
}

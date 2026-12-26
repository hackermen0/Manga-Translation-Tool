/** Languages the raw pages of a series can be in. The server knows the same codes. */
export const LANGUAGES = {
	ja: 'Japanese',
	ko: 'Korean',
	'zh-Hans': 'Chinese (simplified)',
	'zh-Hant': 'Chinese (traditional)'
} as const;

export type Language = keyof typeof LANGUAGES;

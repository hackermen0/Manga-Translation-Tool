import { DEFAULT_TYPESET_STYLE, type MangaBubble } from '$lib/stores/EditorTypes';
import { fontOf, sfxFontOf } from './textLayout';

/** The CSS fonts, each once, that have to be loaded before these bubbles can be lettered. */
export function fontsOf(bubbles: MangaBubble[]): Set<string> {
	return new Set(
		bubbles.map(({ typeset }) =>
			typeset?.sfx
				? sfxFontOf(typeset.fontFamily, 16)
				: fontOf(typeset ?? DEFAULT_TYPESET_STYLE, 16)
		)
	);
}

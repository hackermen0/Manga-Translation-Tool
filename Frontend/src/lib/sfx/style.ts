/** Choosing and changing how a sound effect is lettered. */
import {
	DEFAULT_TYPESET_STYLE,
	type MangaBubble,
	type SfxStyle,
	type TypesetStyle
} from '$lib/stores/EditorTypes';
import { fonts } from '$lib/stores/Fonts.svelte';

/** What the server measured for one sound effect. */
export interface MeasuredSfx {
	id: number;
	/** A caption is ordinary text set over the artwork. */
	kind: 'sfx' | 'caption';
	confident: boolean;
	style: SfxStyle;
}

/** A sound has fewer words than this; more are a sentence set over the artwork. */
const SENTENCE = 6;

export type SfxFill = 'black' | 'dots' | 'grey' | 'white';

/** Fonts for sound effects, by the thickness of their strokes: the user's own, or else a free one. */
export function pickSfxFont(style: SfxStyle): string {
	const size = letterSize(style);
	const weight = style.stroke / size;
	if (style.fill === 'solid' && weight < 0.1) return fonts.first('Kid Kosmic', 'Patrick Hand');
	// Outlined letters need thick strokes, or there is no room for their fill.
	if (style.fill !== 'solid') return fonts.first('Komika Axis', 'Luckiest Guy');
	if (style.roughness > 0.35) return fonts.first('Damn Noisy Kids', 'Permanent Marker');
	return fonts.first('Badaboom BB', 'Bangers');
}

function letterSize(style: SfxStyle): number {
	return Math.max(...style.spine.map((p) => p.size), 1);
}

export function currentFill(style: SfxStyle): SfxFill {
	if (style.fill === 'solid') return 'black';
	if (style.fill === 'hollow') return 'white';
	return style.dotPitch > 0 ? 'dots' : 'grey';
}

/** The changes that give a style another fill, with an outline where it needs one. */
export function withFill(style: SfxStyle, fill: SfxFill): Partial<SfxStyle> {
	if (fill === 'black') return { fill: 'solid', tone: 0 };
	const outline = style.outline || Math.round(Math.max(1.5, 0.05 * letterSize(style)) * 2) / 2;
	if (fill === 'white') return { fill: 'hollow', tone: 255, outline };
	const tone = style.fill === 'tone' ? style.tone : 170;
	return { fill: 'tone', tone, outline, dotPitch: fill === 'dots' ? style.dotPitch || 4 : 0 };
}

/**
 * The typesetting that matches a measured sound effect. Captions get plain text
 * with a white border, and sentences stay as they are, unless the user asked for this
 * one in particular.
 */
export function matchedTypeset(
	bubble: MangaBubble,
	measured: MeasuredSfx,
	asked: boolean
): TypesetStyle {
	const typeset = { ...(bubble.typeset ?? DEFAULT_TYPESET_STYLE) };
	if (measured.kind === 'caption' && !asked) {
		return { ...typeset, sfx: null, outline: true, outlineColor: '#ffffff' };
	}
	const words = bubble.en_text.trim().split(/\s+/).length;
	if (words >= SENTENCE && !typeset.sfx && !asked) return typeset;
	return { ...typeset, sfx: measured.style, fontFamily: pickSfxFont(measured.style) };
}

/** One text's look on another, which stays where it is. Sound effects also keep their shape. */
export function withLookOf(typeset: TypesetStyle | undefined, source: TypesetStyle): TypesetStyle {
	if (!source.sfx || !typeset?.sfx) {
		return { ...source, offsetX: typeset?.offsetX ?? 0, offsetY: typeset?.offsetY ?? 0 };
	}
	const { fill, tone, dotPitch, outline, edge, roughness } = source.sfx;
	return {
		...typeset,
		fontFamily: source.fontFamily,
		sfx: { ...typeset.sfx, fill, tone, dotPitch, outline, edge, roughness }
	};
}

import { fonts } from './Fonts.svelte';

export interface Point {
    x: number;
    y: number;
}

/** A point on the line the letters are set along, with the letters' size there. */
export interface SfxSpinePoint {
    x: number;
    y: number;
    size: number;
}

/** How a sound effect is drawn, as measured from the Japanese one. Lengths in page pixels. */
export interface SfxStyle {
    fill: 'solid' | 'tone' | 'hollow';
    /** Grey of the fill, 0 black to 255 white. */
    tone: number;
    /** Distance between screentone dots, 0 for an even grey. */
    dotPitch: number;
    outline: number;
    /** Width of the white band around the letters. */
    edge: number;
    stroke: number;
    /** 0 clean to 1 ragged. */
    roughness: number;
    /** Degrees, clockwise. */
    tilt: number;
    vertical: boolean;
    /** Relative to the top left of the region's bounding box. */
    spine: SfxSpinePoint[];
    arrange?: 'auto' | 'stacked' | 'rotated' | 'across';
    scale?: number;
    /** Extra room between letters, as a share of their height. */
    spacing?: number;
    /** Extra degrees the whole word is turned by, clockwise. */
    turn?: number;
    /** Bend of the word, from -1 to 1; above 0 the ends of a level word drop. */
    curve?: number;
}

export interface TypesetStyle {
    fontSize: number;
    fontFamily: string;
    fontWeight: string | number;
    fontColor: string;
    offsetX: number;
    offsetY: number;
    lineHeight: number;
    textAlign: 'center' | 'left' | 'right';
    letterSpacing: number;
    autoFit: boolean;
    fontStyle?: 'normal' | 'italic';
    writingMode?: 'horizontal' | 'vertical';
    outline?: boolean;
    outlineColor?: string;
    outlineWidth?: number;
    /** Whether text over the artwork may be wider than its region; unset, if it is sized automatically. */
    spread?: boolean | null;
    /** Set for sound effects lettered in the style of the original. */
    sfx?: SfxStyle | null;
}

export const DEFAULT_TYPESET_STYLE: TypesetStyle = {
    fontSize: 16,
    /** The usual font for manga if the user has added it, or else a free one. */
    get fontFamily() {
        return fonts.first('CC Wild Words', 'Comic Neue');
    },
    fontWeight: 'normal',
    fontColor: '#000000',
    offsetX: 0,
    offsetY: 0,
    lineHeight: 1.2,
    textAlign: 'center',
    letterSpacing: 0.5,
    autoFit: true,
    fontStyle: 'normal',
    writingMode: 'horizontal',
    outline: false,
    outlineColor: '#ffffff',
    outlineWidth: 2
};

export interface MangaBubble {
    id: number;
    points: Point[];
    ja_text: string;
    en_text: string;
    typeset?: TypesetStyle;
    is_sfx?: boolean;
}

export interface RedrawingStroke {
    points: Point[];
    brushSize: number;
    brushColor: string;
    type: 'eraser' | 'restore' | 'heal' | 'clone';
    hardness?: number;
    sourceMode?: 'auto' | 'manual';
    sourceAnchor?: Point | null;
    deltaX?: number;
    deltaY?: number;
}

export interface MangaPage {
    pageId: string;
    originalFilename: string;
    originalUrl: string;
    inpaintedUrl: string | null;
    bubbles: MangaBubble[];
    detected: boolean;
    redrawingStrokes: RedrawingStroke[];
}

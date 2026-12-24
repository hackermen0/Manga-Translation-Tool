/** Turns the bare shape of the letters into lettering with a fill, outline and white edge. */
import type { SfxStyle } from '$lib/stores/EditorTypes';
import { seeded } from './layout';

/** Coverage from 0 to 1 per pixel, row by row. */
export interface Shape {
	width: number;
	height: number;
	cover: Float32Array;
}

/** Squared distance from every pixel to the nearest one where `inside` holds. */
function squaredDistance(shape: Shape, inside: (cover: number) => boolean): Float32Array {
	const { width, height, cover } = shape;
	const FAR = 1e9;
	const grid = Float32Array.from(cover, (c) => (inside(c) ? 0 : FAR));
	const size = Math.max(width, height);
	const line = new Float32Array(size);
	const parabola = new Int32Array(size);
	const border = new Float32Array(size + 1);

	// Lower envelope of parabolas (Felzenszwalb & Huttenlocher), down then across.
	const sweep = (count: number, offset: number, step: number) => {
		for (let i = 0; i < count; i++) line[i] = grid[offset + i * step];
		let k = 0;
		parabola[0] = 0;
		border[0] = -Infinity;
		border[1] = Infinity;
		const crossing = (q: number, p: number) =>
			(line[q] + q * q - (line[p] + p * p)) / (2 * q - 2 * p);
		for (let q = 1; q < count; q++) {
			let s = crossing(q, parabola[k]);
			while (s <= border[k]) s = crossing(q, parabola[--k]);
			parabola[++k] = q;
			border[k] = s;
			border[k + 1] = Infinity;
		}
		k = 0;
		for (let q = 0; q < count; q++) {
			while (border[k + 1] < q) k++;
			grid[offset + q * step] = (q - parabola[k]) ** 2 + line[parabola[k]];
		}
	};
	for (let x = 0; x < width; x++) sweep(height, x, width);
	for (let y = 0; y < height; y++) sweep(width, y * width, 1);
	return grid;
}

/** Distance to the letters' edge: positive outside, negative inside. */
export function edgeDistance(shape: Shape): Float32Array {
	const outside = squaredDistance(shape, (c) => c >= 0.5);
	const inside = squaredDistance(shape, (c) => c < 0.5);
	return outside.map((d, i) => (d > 0 ? Math.sqrt(d) - 0.5 : 0.5 - Math.sqrt(inside[i])));
}

/** Smooth noise from -1 to 1 that wanders over about `wavelength` pixels. */
function wander(random: () => number, width: number, height: number, wavelength: number) {
	const columns = Math.ceil(width / wavelength) + 2;
	const knots = Float32Array.from(
		{ length: columns * (Math.ceil(height / wavelength) + 2) },
		() => random() * 2 - 1
	);
	const ease = (t: number) => t * t * (3 - 2 * t);
	return (x: number, y: number) => {
		const [gx, gy] = [x / wavelength, y / wavelength];
		const [ix, iy] = [Math.floor(gx), Math.floor(gy)];
		const [fx, fy] = [ease(gx - ix), ease(gy - iy)];
		const at = (dx: number, dy: number) => knots[(iy + dy) * columns + ix + dx];
		const top = at(0, 0) + (at(1, 0) - at(0, 0)) * fx;
		const bottom = at(0, 1) + (at(1, 1) - at(0, 1)) * fx;
		return top + (bottom - top) * fy;
	};
}

/**
 * RGBA pixels of the finished lettering. Lengths in `style` are page pixels and
 * `scale` is how many shape pixels make one; `left` and `top` are the shape's
 * place on the page, so that screentone dots line up with it.
 */
export function paintSfx(
	shape: Shape,
	style: SfxStyle,
	scale: number,
	seed: number,
	left = 0,
	top = 0
): Uint8ClampedArray {
	const { width, height } = shape;
	const distance = edgeDistance(shape);
	const pixels = new Uint8ClampedArray(width * height * 4);

	let deepest = 0;
	for (const d of distance) if (-d > deepest) deepest = -d;
	const outlined = style.fill !== 'solid';
	// The fill has to show, however small the letters are: thin the outline first,
	// then thicken the letters.
	const outline = outlined
		? Math.max(Math.min(style.outline * scale, 0.4 * deepest), 0.8 * scale)
		: 0;
	const grow = outlined ? Math.max(0, 2.2 * outline - deepest) : 0;
	const edge = style.edge * scale;

	const random = seeded(seed);
	const stroke = Math.max(2 * deepest, 4);
	const swing = style.roughness * 0.12 * stroke;
	const coarse = wander(random, width, height, Math.max(3, 0.9 * stroke));
	const fine = wander(random, width, height, Math.max(2, 0.3 * stroke));

	// Strokes too narrow for a few dots get the grey those dots would make.
	const inner = 2 * (deepest + grow - outline);
	const pitch = inner >= 2.5 * style.dotPitch * scale ? style.dotPitch * scale : 0;
	const darkness = 1 - style.tone / 255;
	const dot = pitch * Math.sqrt(darkness / Math.PI);
	const step = (d: number) => Math.min(Math.max(0.5 - d, 0), 1); // soft edge, 1 px wide

	for (let y = 0; y < height; y++) {
		for (let x = 0; x < width; x++) {
			const i = y * width + x;
			const rough = swing ? swing * (0.7 * coarse(x, y) + 0.3 * fine(x, y)) : 0;
			const d = distance[i] + rough - grow;
			const inEdge = edge > 0 ? step(distance[i] - grow - edge) : 0;
			const inLetter = step(d);
			const alpha = Math.max(inEdge, inLetter);
			if (alpha <= 0) continue;

			let grey = style.fill === 'solid' ? style.tone : 0;
			if (outlined) {
				let fill = 255;
				if (style.fill === 'tone') {
					fill = style.tone;
					if (pitch > 0) {
						// Dots on a grid turned by 45 degrees.
						const [px, py] = [x + left * scale, y + top * scale];
						const u = (px + py) / Math.SQRT2 / pitch;
						const v = (px - py) / Math.SQRT2 / pitch;
						const off = Math.hypot(u - Math.round(u), v - Math.round(v)) * pitch;
						fill = 255 * (1 - step(off - dot));
					}
				}
				grey = fill * step(d + outline);
			}
			const value = grey * inLetter + 255 * (1 - inLetter);
			pixels[i * 4] = pixels[i * 4 + 1] = pixels[i * 4 + 2] = value;
			pixels[i * 4 + 3] = alpha * 255;
		}
	}
	return pixels;
}

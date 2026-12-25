/** Reads and changes the translation settings. The server never sends an API key back. */
import { BACKEND_URL } from '$lib/config';

export interface TranslationModel {
	id: string;
	name: string;
	about: string;
	free_tier: boolean;
	/** The least thinking the model allows. Thinking is charged as output. */
	thinking: string;
	/** US dollars per million tokens. */
	input_price: number;
	output_price: number;
}

export interface TranslationSettings {
	/** The key saved in the app, which is used before the one from .env. */
	saved_key: { ending: string } | null;
	/** `can_delete` is false for a system variable, which only the user can remove. */
	env_key: { ending: string; place: string; can_delete: boolean } | null;
	stored_in: string;
	model: string;
	send_image: boolean;
	half_price: boolean;
	models: TranslationModel[];
	prices_checked: string;
}

/** What this computer has used. */
export interface TranslationUsage {
	month: { requests: number; tokens: number; dollars: number; requests_without_price: number };
	/** The latest translations, newest first. */
	recent: {
		at: string;
		chapter: string;
		page: string;
		model: string;
		/** Whether the page image was sent. Missing for translations from before this was noted. */
		image?: boolean;
		texts: number;
		/** Texts Gemini gave no answer for. */
		skipped: number;
		tokens: number;
		/** Null when the model's price is not known. */
		dollars: number | null;
		half_price: boolean;
	}[];
}

async function request<T>(method: string, path = '', body?: unknown): Promise<T> {
	const response = await fetch(`${BACKEND_URL}/api/settings/translation${path}`, {
		method,
		headers: body ? { 'Content-Type': 'application/json' } : undefined,
		body: body ? JSON.stringify(body) : undefined
	});
	if (!response.ok) {
		const { detail } = await response.json().catch(() => ({}));
		throw new Error(
			typeof detail === 'string' ? detail : `Server responded with status ${response.status}`
		);
	}
	return response.json();
}

export const loadSettings = () => request<TranslationSettings>('GET');
export const loadUsage = () => request<TranslationUsage>('GET', '/usage');
export const saveKey = (key: string) =>
	request<TranslationSettings>('PUT', '/key', { api_key: key });
export const deleteKey = (which: 'saved' | 'env') =>
	request<TranslationSettings>('DELETE', which === 'saved' ? '/key' : '/env-key');
export const savePreferences = (preferences: {
	model: string;
	send_image: boolean;
	half_price: boolean;
}) => request<TranslationSettings>('PUT', '', preferences);
export const testKey = () => request<{ ok: boolean; message: string }>('POST', '/test');

// Average tokens for one page of a 7-page chapter, measured with Gemini Helium.
const PAGE_TOKENS = {
	text: { input: 270, output: 80 },
	image: { input: 1400, output: 80 }
};
/** Roughly what "low" thinking adds to a page. */
const THINKING_TOKENS = 500;

/** Such as "0.14¢" or "$1.20". */
export function money(dollars: number): string {
	return dollars < 1 ? `${(dollars * 100).toFixed(2)}¢` : `$${dollars.toFixed(2)}`;
}

/** Rough cost of translating a page on a paid key. */
export function pageCost(model: TranslationModel, withImage: boolean, halfPrice: boolean): string {
	const tokens = PAGE_TOKENS[withImage ? 'image' : 'text'];
	const output = tokens.output + (model.thinking === 'minimal' ? 0 : THINKING_TOKENS);
	const dollars = (tokens.input * model.input_price + output * model.output_price) / 1e6;
	return money(halfPrice ? dollars / 2 : dollars);
}

import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig(({ mode }) => ({
	plugins: [sveltekit(), tailwindcss()],
	// Tests would mark the dev server's bundled packages as outdated, so they get their own folder.
	cacheDir: mode === 'test' ? 'node_modules/.vite-test' : 'node_modules/.vite',
	optimizeDeps: {
		// Vite finds these only once the page is open, and then has to reload it.
		include: [
			'@dnd-kit-svelte/core',
			'@dnd-kit-svelte/sortable',
			'@dnd-kit-svelte/utilities',
			'bits-ui',
			'clsx',
			'hyphen/en-us',
			'jszip',
			'tailwind-merge'
		],
		// Icons are imported one by one, so there is nothing to bundle.
		exclude: ['@lucide/svelte']
	},
	// By default this is IPv6 only, which some VPNs block even within the computer.
	server: { host: '127.0.0.1' }
}));

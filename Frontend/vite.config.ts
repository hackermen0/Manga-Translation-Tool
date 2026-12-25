import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
	plugins: [sveltekit(), tailwindcss()],
	// By default this is IPv6 only, which some VPNs block even within the computer.
	server: { host: '127.0.0.1' }
});

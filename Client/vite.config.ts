import { defineConfig } from 'vitest/config';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';

// Where the client is served from: the site's root (the old pages are at /old/ until they go, R40-1). SF_BASE=/x serves it under /x.
const base = (process.env.SF_BASE ?? '') as '' | `/${string}`;
// The local Python server, for `npm run dev` (it answers /api/...).
const api = process.env.SF_API ?? 'http://localhost:8080';

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: {
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// A static single-page app: no server code, the same JSON API as the old pages (R38-1).
			adapter: adapter({ fallback: '200.html' }),
			paths: { base }
		})
	],
	server: { proxy: { '/api': api } },
	test: {
		expect: { requireAssertions: true },
		projects: [
			{
				extends: './vite.config.ts',
				test: {
					name: 'unit',
					environment: 'node',
					include: ['src/**/*.{test,spec}.{js,ts}'],
					exclude: ['src/**/*.svelte.{test,spec}.{js,ts}']
				}
			}
		]
	}
});

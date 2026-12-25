import { defineConfig } from 'vitest/config';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { coverageOptions } from './coverage.config.js';
import { execSync } from 'node:child_process';

// Where the client is served from: the site's root. SF_BASE=/x serves it under /x.
const base = (process.env.SF_BASE ?? '') as '' | `/${string}`;
// The local Python server, for `npm run dev` (it answers /api/... and /engine/...).
const api = process.env.SF_API ?? 'http://localhost:8080';

// The app's version, YYYYMMDD.rrrr: the day of the last commit and the number of commits (SF_VERSION overrides it,
// for builds without git). Shown on the help page; a new one makes open pages offer to reload.
function appVersion(): string {
	if (process.env.SF_VERSION) return process.env.SF_VERSION;
	const git = (a: string) => execSync(`git ${a}`, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
	try {
		return `${git('log -1 --format=%cd --date=format:%Y%m%d')}.${git('rev-list --count HEAD').padStart(4, '0')}`;
	} catch {
		return new Date().toISOString().slice(0, 10).replaceAll('-', '') + '.0000';
	}
}

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: {
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// A static single-page app: no server code, the same JSON API as the old pages (R38-1).
			adapter: adapter({ fallback: '200.html' }),
			paths: { base },
			version: { name: appVersion(), pollInterval: 300_000 }
		})
	],
	// To measure test coverage: source maps, and not minified, so that places in the sources match those of the unit tests.
	...(process.env.SF_COVERAGE ? { build: { sourcemap: true, minify: false as const } } : {}),
	server: { proxy: { '/api': api, '/engine': api } },
	test: {
		coverage: { reportsDirectory: 'coverage/unit', provider: 'custom', customProviderModule: 'vitest-monocart-coverage', coverageReportOptions: { ...coverageOptions, outputDir: process.env.SF_COVERAGE, reports: ['raw'] } } as never,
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

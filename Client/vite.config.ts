import { defineConfig } from 'vitest/config';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { coverageOptions } from './coverage.config.js';
import { execSync } from 'node:child_process';
import project from '../project.json' with { type: 'json' };

// Where the client is served from: the site's root. SF_BASE=/x serves it under /x.
const base = (process.env.SF_BASE ?? '') as '' | `/${string}`;
// The local Python server, for `npm run dev` (it answers /api/... and /engine/...).
const api = process.env.SF_API ?? 'http://localhost:8200';

// The pages' version, YYYYMMDD.nnnn: the day they were put on AWS and how many times that had been done that day; release.py
// gives it as SF_VERSION. Any other build has the day of the last commit, and 0000. Shown on the help page together with those
// of the other parts; a new one makes open pages offer to reload.
function appVersion(): string {
	if (process.env.SF_VERSION) return process.env.SF_VERSION;
	try {
		return execSync('git log -1 --format=%cd --date=format:%Y%m%d', { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim() + '.0000';
	} catch {
		return new Date().toISOString().slice(0, 10).replaceAll('-', '') + '.0000';
	}
}

export default defineConfig({
	define: { __SITE__: JSON.stringify({ name: project.name, domain: project.domain }) },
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

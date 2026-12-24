import { existsSync, readFileSync } from 'node:fs';
import MCR from 'monocart-coverage-reports';
import { coverageOptions } from '../../coverage.config.js';

/** Add one page's coverage to this run's raw data; `scripts/coverage.sh` merges the runs into one report. The parts run
 * on servers with different ports: the same script gets the same address, so that they add up. */
export async function addCoverageReport(entries: { url: string }[]): Promise<void> {
	const ours = entries.filter((e) => e.url.includes('/_app/')).flatMap((e) => {
		const path = new URL(e.url).pathname, map = `build${path}.map`;
		if (!existsSync(map)) return [];
		const sourceMap = JSON.parse(readFileSync(map, 'utf8'));
		// a script made only of libraries (Svelte itself) has none of our code
		return sourceMap.sources.some((s: string) => /(^|\/)src\/(lib|routes)\//.test(s)) ? [{ ...e, url: `http://starfall${path}`, sourceMap }] : [];
	});
	// a page opened again reports its scripts again: one report call keeps only one of each address, so add them in rounds
	const rounds: (typeof ours)[] = [];
	for (const e of ours) {
		const r = rounds.find((x) => !x.some((y) => y.url === e.url));
		if (r) r.push(e);
		else rounds.push([e]);
	}
	for (const r of rounds) await new MCR.CoverageReport({ ...coverageOptions, outputDir: process.env.SF_COVERAGE, reports: ['raw'] }).add(r as never);
}

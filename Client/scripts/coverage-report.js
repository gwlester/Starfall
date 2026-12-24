// Merge the raw coverage of the test runs (scripts/coverage.sh) and check it against the target.
import { existsSync, readdirSync } from 'node:fs';
import MCR from 'monocart-coverage-reports';
import { coverageOptions } from '../coverage.config.js';
import { compilerBranch } from './svelte-branches.js';

const TARGET = 90;
const raw = 'coverage/raw';
const inputDir = readdirSync(raw).map((d) => (existsSync(`${raw}/${d}/raw`) ? `${raw}/${d}/raw` : `${raw}/${d}/.cache`));
const report = new MCR.CoverageReport({ ...coverageOptions, inputDir, outputDir: 'coverage/report', reports: ['v8', 'v8-json', 'json-summary'] });
const { summary, files } = await report.generate();
const kinds = ['lines', 'branches', 'functions'];
if (process.argv.includes('--files'))
	for (const f of [...files].sort((a, b) => a.summary.lines.pct - b.summary.lines.pct))
		console.log(kinds.map((k) => `${f.summary[k].covered}/${f.summary[k].total}`.padStart(9)).join(' '), f.sourcePath);
// branches: only the ones we wrote; Svelte adds more of its own (scripts/svelte-branches.js)
const count = { total: 0, covered: 0 };
for (const f of files) {
	const not = f.sourcePath.endsWith('.svelte') ? compilerBranch(f.source) : () => false;
	for (const b of f.data.branches) if (!b.ignored && !not(b)) (count.total++, (count.covered += b.count ? 1 : 0));
}
const pct = { ...Object.fromEntries(kinds.map((k) => [k, summary[k].pct])), branches: Math.round((10000 * count.covered) / count.total) / 100 };
console.log('Client coverage: ' + kinds.map((k) => `${k} ${pct[k]}%`).join(', ') + ` (each must be over ${TARGET}%; branches with Svelte's own: ${summary.branches.pct}%)`);
process.exitCode = kinds.every((k) => pct[k] > TARGET) ? 0 : 1;

import { defineConfig } from '@playwright/test';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

// Click-through tests (R40-9) against the real local Python server in dev mode, with a fresh database, serving the
// built client at /new/. Run `npm run build` first (`npm run test:e2e` does).
const port = Number(process.env.SF_E2E_PORT || 8111);
const db = join(tmpdir(), `starfall-e2e-${port}.db`);

export default defineConfig({
	testDir: 'tests/e2e',
	testMatch: '**/*.e2e.ts',
	fullyParallel: false,
	workers: 1,
	use: { baseURL: `http://localhost:${port}`, channel: 'chrome', headless: true },
	webServer: {
		command: `rm -f ${db} && cd ../Server && PYTHONPATH=. .venv/bin/python ../Client/tests/e2e/seed.py ${db} && PORT=${port} STARFALL_DB=${db} STARFALL_LOG=${db}.log PYTHONPATH=. .venv/bin/python -m local.server --dev`,
		url: `http://localhost:${port}/api/dev/users`,
		reuseExistingServer: false,
		timeout: 30_000
	}
});

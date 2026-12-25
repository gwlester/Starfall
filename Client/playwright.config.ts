import { defineConfig } from '@playwright/test';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

// Click-through tests (R40-9) against the real local Python server in dev mode, with a fresh database, serving the
// built client at /. Run `npm run build` first (`npm run test:e2e` does).
const port = Number(process.env.SF_E2E_PORT || 8111);
const db = join(tmpdir(), `starfall-e2e-${port}.db`);
const awsDb = join(tmpdir(), `starfall-e2e-${port + 1}.db`);
/** The AWS-mode server's address, for tests/e2e/aws.e2e.ts. */
process.env.SF_E2E_AWS = `http://localhost:${port + 1}`;

export default defineConfig({
	testDir: 'tests/e2e',
	testMatch: '**/*.e2e.ts',
	fullyParallel: false,
	workers: 1,
	// The service worker is off: now and then a request went past the answers a test makes up (page.route). pwa.e2e.ts has it on.
	use: { baseURL: `http://localhost:${port}`, channel: 'chrome', headless: true, serviceWorkers: 'block' },
	webServer: [server(port, db, ''), server(port + 1, awsDb, 'STARFALL_MODE=aws')]
});

/** A test server; the second acts as if on AWS (subscription rules, AWS screens; tests/e2e/aws.e2e.ts). */
function server(p: number, file: string, env: string) {
	return {
		command: `rm -f ${file} && cd ../Server && PYTHONPATH=. .venv/bin/python ../Client/tests/e2e/seed.py ${file} && ${env} STARFALL_HOST=127.0.0.1 PORT=${p} STARFALL_DB=${file} STARFALL_LOG=${file}.log PYTHONPATH=. .venv/bin/python -m local.server --dev`,
		url: `http://localhost:${p}/api/dev/users`,
		reuseExistingServer: false,
		timeout: 30_000
	};
}

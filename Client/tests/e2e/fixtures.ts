import { addCoverageReport } from './coverage.ts';
import { test as base, type Page } from '@playwright/test';
export { expect } from '@playwright/test';
export type { APIRequestContext, Page } from '@playwright/test';

/** With SF_COVERAGE set, every page a test opens records which of the client's code it ran (see scripts/coverage.sh). */
export const test = base.extend<{ record: void }>({
	record: [async ({ browser, context }, use) => {
		if (!process.env.SF_COVERAGE) return void (await use());
		const pages: Page[] = [];
		const start = (p: Page) => p.coverage.startJSCoverage({ resetOnNavigation: false });
		const save = async (p: Page) => {
			if (!pages.includes(p) || p.isClosed()) return;
			pages.splice(pages.indexOf(p), 1);
			await addCoverageReport(await p.coverage.stopJSCoverage());
		};
		const watch = async (p: Page) => {
			pages.push(p);
			await start(p);
			const close = p.close.bind(p), goto = p.goto.bind(p), reload = p.reload.bind(p);
			// the browser forgets what ran on a page once it is left: keep it before going on
			const keep = async () => { await save(p); pages.push(p); await start(p); };
			p.goto = async (url, o) => { await keep(); return goto(url, o); };
			p.reload = async (o) => { await keep(); return reload(o); };
			p.close = async (o) => { await save(p); await close(o); };
			return p;
		};
		const wrap = (c: typeof context) => {
			const open = c.newPage.bind(c), close = c.close.bind(c);
			c.newPage = async () => watch(await open());
			c.close = async (o) => { for (const p of c.pages()) await save(p); await close(o); };
			return c;
		};
		wrap(context);
		const newContext = browser.newContext;
		browser.newContext = async (o) => wrap(await newContext.call(browser, o));
		await use();
		browser.newContext = newContext;
		for (const p of [...pages]) await save(p);
	}, { auto: true }]
});

import { addCoverageReport } from './coverage.ts';
import { test as base, type BrowserContext, type Page } from '@playwright/test';
export { expect } from '@playwright/test';
export type { APIRequestContext, Page } from '@playwright/test';

/** With SF_COVERAGE set, every page a test opens records which of the client's code it ran (see scripts/coverage.sh). */
/** Folding sections start closed. Most tests are not about that, so they begin with the lists and the Admin sections opened,
 * as by a player who opened them before; `test.use({ folded: true })` for a first visit. */
const openSections = (c: BrowserContext) => c.addInitScript(() => {
	try {
		if (localStorage.getItem('starfall.lobby.open') === null) localStorage.setItem('starfall.lobby.open', '["needsub","mine","open","others"]');
		if (localStorage.getItem('adminOpen') === null) localStorage.setItem('adminOpen', 'users,ais,quick,games,waiting,maps,themes,announcements,feedback,messages');
	} catch { /* no storage on this page */ }
});

/** The report that opens when a turn was played is in the way of most tests: close it when it shows. `test.use({ reports: true })` to keep it. */
const closeReports = (c: BrowserContext) => c.on('page', (p) => {
	void p.addLocatorHandler(p.locator('[data-turn-report]'), (d) => d.getByRole('button', { name: 'Dismiss' }).click()).catch(() => {});
});

export const test = base.extend<{ record: void; folded: boolean; reports: boolean; opened: void }>({
	folded: [false, { option: true }],
	reports: [false, { option: true }],
	opened: [async ({ browser, context, folded, reports }, use) => {
		const prepare = async (c: BrowserContext) => {
			if (!reports) closeReports(c);
			if (!folded) await openSections(c);
		};
		await prepare(context);
		const newContext = browser.newContext;
		browser.newContext = async (o) => {
			const c = await newContext.call(browser, o);
			await prepare(c);
			return c;
		};
		await use();
		browser.newContext = newContext;
	}, { auto: true }],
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

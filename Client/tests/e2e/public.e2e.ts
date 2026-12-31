import { test, expect } from './fixtures.ts';
import { asDevUser } from './util.ts';

test('the public pages can be read without running anything', async ({ browser, request, baseURL }) => {
	const c = await browser.newContext({ javaScriptEnabled: false }), page = await c.newPage(), seen = new Set<string>();
	const map = await (await request.get('/sitemap.xml')).text(), at = [...map.matchAll(/<loc>https:\/\/[^/]+(\/[^<]*)<\/loc>/g)].map((m) => m[1]);
	expect(at.length).toBeGreaterThan(12);
	for (const p of at) {
		expect((await page.goto(baseURL + p))!.status(), p).toBe(200);
		await expect(page.locator('h1')).toHaveCount(1);
		expect((await page.locator('main').innerText()).length, p).toBeGreaterThan(400);
		expect(await page.locator('title').count(), p).toBe(1);
		await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', new RegExp(`^https://[^/]+${p}$`));
		await expect(page.locator('meta[name="description"]')).toHaveCount(1);
		const said = (await page.locator('meta[name="description"]').getAttribute('content'))!.length;      // what search engines show in full
		expect(said, p).toBeGreaterThan(25);
		expect(said, p).toBeLessThanOrEqual(160);
		await expect(page.locator('meta[name="robots"]')).toHaveCount(0);
		seen.add(await page.title());
		for (const ld of await page.locator('script[type="application/ld+json"]').allTextContents()) JSON.parse(ld);
	}
	expect(seen.size).toBe(at.length);                                            // each has a title of its own
	await c.close();
});

test('addresses that do not exist are not found, and the app stays out of search', async ({ request }) => {
	for (const p of ['/nothing', '/how-to-play/nothing', '/how-to-play/battles/more']) expect((await request.get(p)).status(), p).toBe(404);
	const app = await request.get('/games/abc');
	expect(app.status()).toBe(200);
	expect(await app.text()).toContain('name="robots" content="noindex"');
	expect(await (await request.get('/robots.txt')).text()).toContain('Sitemap: https://');
});

test('each page anyone may open says once, as its main heading, what it is about', async ({ page }) => {
	for (const [p, name] of [['help', 'Help'], ['subscribe', /^Subscriptions/], ['art', 'Sun Barons art sets'], ['terms', 'Terms of service'], ['privacy', 'Privacy'], ['license', 'License and credits']] as const) {
		await page.goto('/' + p);
		await expect(page.getByRole('heading', { level: 1 })).toHaveText(name);
		await page.screenshot({ path: test.info().outputPath(`${p}.png`) });
	}
});

test('the front page is for visitors; players see their games', async ({ page }) => {
	const wrong: string[] = [];
	page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) wrong.push(m.text()); });
	page.on('pageerror', (e) => wrong.push(String(e)));
	await page.goto('/');
	await expect(page.getByRole('heading', { level: 1, name: 'Sun Barons' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
	await page.screenshot({ path: test.info().outputPath('front.png'), fullPage: true });
	await page.getByRole('main').getByRole('link', { name: 'Battles and conquest' }).click();
	await expect(page.getByRole('heading', { level: 1, name: 'Battles and conquest' })).toBeVisible();
	await expect(page).toHaveTitle(/Battles and conquest/);
	await page.screenshot({ path: test.info().outputPath('guide.png') });
	await page.reload();
	await expect(page.getByRole('heading', { level: 1, name: 'Battles and conquest' })).toBeVisible();
	expect(wrong.filter((w) => !/Failed to load resource|blocked by Playwright/.test(w))).toEqual([]);
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto('/');
	await expect(page.getByRole('button', { name: 'Try the tutorial' })).toBeEnabled();
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
	await page.screenshot({ path: test.info().outputPath('phone.png') });

	await page.setViewportSize({ width: 1280, height: 800 });
	await asDevUser(page, 'player1');
	await page.route('**/api/me', async (r) => { await new Promise((f) => setTimeout(f, 600)); await r.continue(); });
	await page.goto('/');
	await expect(page.locator('.known-show')).toBeVisible();                       // no flash of the visitors' page
	await expect(page.getByRole('heading', { level: 1, name: 'Sun Barons' })).toBeHidden();
	await expect(page.getByRole('link', { name: 'Create a game', exact: true })).toBeVisible();
	await expect(page).toHaveTitle('Sun Barons');
});

import { expect, test, type Page } from './fixtures.ts';
import { onAws } from './pretend.ts';
import { asDevUser } from './util.ts';

// Every page uses the whole window on a wide screen, and never needs sideways scrolling, there or on a phone.
const WIDE = 1864;
/** How far right the page's own content reaches (its boxes and text, not empty containers), and how far it scrolls sideways. */
const reach = (page: Page) => page.evaluate(() => {
	let right = 0;
	const walk = document.createTreeWalker(document.querySelector('main, .samples')!, NodeFilter.SHOW_TEXT);
	for (let n = walk.nextNode(); n; n = walk.nextNode()) {
		if (!n.textContent!.trim()) continue;
		const r = document.createRange();
		r.selectNodeContents(n);
		for (const b of r.getClientRects()) right = Math.max(right, b.right);
	}
	return { right, over: document.documentElement.scrollWidth - innerWidth };
});
async function check(page: Page, name: string, least = 0.7) {
	for (const [width, height] of [[WIDE, 1000], [390, 800]]) {
		await page.setViewportSize({ width, height });
		await page.waitForTimeout(150);
		if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/w-${name}-${width}.png`, fullPage: true });
		const r = await reach(page);
		if (width === WIDE) expect.soft(r.right, `${name}: the content reaches across`).toBeGreaterThan(WIDE * least);
		expect.soft(r.over, `${name}: sideways scrolling at ${width}`).toBeLessThanOrEqual(0);
	}
	await page.setViewportSize({ width: WIDE, height: 1000 });
}

test('wide screens: the pages of a player', async ({ page }) => {
	await asDevUser(page, 'player1');
	const game = await page.locator('[data-game="Demo"]').first().getByRole('link', { name: 'Details' }).getAttribute('href');
	for (const [name, path, seen] of [['games', '/', '[data-game="Demo"]'], ['create', '/create', '#cName'], ['maps', '/maps', '[data-map]'], ['themes', '/themes', 'h3'],
		['account', '/account', '#delete'], ['details', game!, '[data-testid="game-settings"] dt'], ['help', '/help', 'details.section'], ['messages', '/messages', 'main select']]) {
		await page.goto(path);
		await expect(page.locator(seen).first()).toBeVisible();
		await check(page, name, ['games', 'messages'].includes(name) ? 0.4 : 0.7);                                   // as many cards as there are
	}
});

test('wide screens: the pages anyone may read, and signing in', async ({ page }) => {
	const w = await onAws(page, { roles: ['join', 'admin'] }, {});
	Object.assign(w.answers, { '/api/me/passkeys': {}, '/api/games': { mine: [], open: [], others: [] }, '/api/tutorials': {} });
	w.me.plan = { ...w.me.plan, subscribed: true, subscribed_until: 1829606400, bought: 'active', renews: true, billing: { url: 'https://billing.example/', store: 'shop.example/x', product: 'year', price: 'US$12 a year', player: 's' } };
	for (const name of ['subscribe', 'account', 'terms', 'privacy', 'license']) {
		await page.goto('/' + name);
		await expect(page.locator('main h2').first()).toBeVisible();
		await check(page, 'aws-' + name);
	}
	w.me.terms_needed = '1';
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Please agree' })).toBeVisible();
	await check(page, 'agree');
	w.me.terms_needed = null;
	w.me.user = null;
	await page.goto('/subscribe');
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
	await check(page, 'aws-signin', 0.4);
	w.me.cloud = undefined;
	await page.goto('/help');
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'New here?' })).toBeVisible();
	await check(page, 'signin', 0.4);
});

test('the red "Delete my account" button can be read in every look', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/account');
	await expect(page.locator('#art option').nth(3)).toBeAttached();
	const looks = await page.locator('#art option').evaluateAll((o) => o.map((x) => (x as HTMLOptionElement).value).filter(Boolean));
	expect(looks.length).toBeGreaterThan(2);
	for (const look of looks) {
		await page.locator('#art').selectOption(look);
		const ratio = await page.getByRole('button', { name: 'Delete my account' }).evaluate((b) => {
			const light = (c: string) => {
				const x = document.createElement('canvas').getContext('2d')!;
				x.fillStyle = c;
				x.fillRect(0, 0, 1, 1);
				const [r, g, bl] = [...x.getImageData(0, 0, 1, 1).data].map((v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
				return 0.2126 * r + 0.7152 * g + 0.0722 * bl + 0.05;
			}, s = getComputedStyle(b), [a, c] = [light(s.color), light(s.backgroundColor)];
			return Math.max(a, c) / Math.min(a, c);
		});
		if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/look-${look}.png` });
		expect.soft(ratio, look).toBeGreaterThan(4.5);
	}
});

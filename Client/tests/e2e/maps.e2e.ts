import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';
import { ART_SETS } from '../../src/lib/art/sets.js';

// ToDo 9: creators' star maps, the admin's review, and games on other maps.

test('a creator generates a map, paints a cloud, saves it and offers it; an admin approves it', async ({ page }) => {
	page.on('dialog', (d) => d.accept(''));
	await asDevUser(page, 'player1');
	await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Maps' }).click();
	await page.getByLabel('Name', { exact: true }).first().fill('E2E Six');
	await page.getByLabel('Stars', { exact: true }).fill('60');
	await page.getByLabel('Players', { exact: true }).selectOption('6');
	await page.getByRole('button', { name: 'Generate' }).click();
	const editor = page.getByTestId('map-editor');
	await expect(editor).toBeVisible();
	await expect(page.locator('[data-entry]')).toHaveCount(6);
	await expect(page.getByTestId('map-check')).toContainText('All checks pass');

	const discs = async () => +((await page.locator('section#editor p.muted').first().textContent()) || '').match(/(\d+) cloud discs/)![1];
	const before = await discs();
	await page.getByLabel('Paint cloud').check();
	const b = (await editor.boundingBox())!;
	await page.mouse.move(b.x + 40, b.y + 40);
	await page.mouse.down();
	for (let i = 1; i < 8; i++) await page.mouse.move(b.x + 40 + i * 12, b.y + 40);
	await page.mouse.up();
	expect(await discs()).toBeGreaterThan(before);

	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByRole('status')).toHaveText('Saved.');
	const row = page.locator('[data-map]').filter({ hasText: 'E2E Six' });
	await expect(row).toContainText('private');
	await row.getByRole('button', { name: 'Offer to everyone' }).click();
	await expect(row).toContainText('waiting for an admin');

	await asDevUser(page, 'player3');
	await page.goto('/admin');
	const waiting = page.locator('[data-review]').filter({ hasText: 'E2E Six' });
	await waiting.getByRole('button', { name: 'Approve', exact: true }).click();
	await expect(page.getByRole('status')).toContainText('is public');

	await asDevUser(page, 'player2');
	await page.goto('/maps');
	await expect(page.locator('[data-map]').filter({ hasText: 'E2E Six' })).toBeVisible();
	await page.goto('/create');
	await page.locator('#cMap').selectOption((await page.locator('#cMap option', { hasText: 'E2E Six' }).getAttribute('value'))!);
	await expect(page.getByLabel('Players', { exact: true }).locator('option')).toHaveCount(5);   // 2 to 6
});

test('a game on a new random map for six players', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Name').fill('Random six');
	await page.locator('#cMap').selectOption('__random');
	await page.getByLabel('number of stars').fill('70');
	await page.getByLabel('Players', { exact: true }).selectOption('6');
	await page.getByLabel(/players may share a race/).check();
	await page.getByLabel('Turn time limit').selectOption('');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('heading', { name: 'Random six' })).toBeVisible();
	await expect(page.getByTestId('game-settings').getByText(/Random map \(70 stars\)/)).toBeVisible();
	await page.getByRole('button', { name: 'Show the map' }).click();
	const shown = page.getByRole('dialog', { name: /Random map/ });
	await expect(shown.locator('[data-star]')).toHaveCount(70);
	await expect(shown.locator('[data-entry]')).toHaveCount(6);
	await expect(shown).not.toContainText('home');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/map-random.png` });
	await shown.getByRole('button', { name: 'Close' }).click();
	await expect(shown).toHaveCount(0);
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: /Start/ }).click();
	await page.getByRole('link', { name: /Play/ }).first().click();
	await expect(page.getByTestId('status')).toContainText('Turn 1');
	await expect(page.locator('.clouds path').first()).toBeAttached();
});

test('the original map can be viewed and copied, but not changed in place', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/maps');
	const orig = page.locator('[data-map="original"]');
	await orig.getByRole('button', { name: 'View' }).click();
	await expect(page.locator('[data-star="Draconis"]')).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Map tools' })).toHaveCount(0);
	await orig.getByRole('button', { name: 'Copy to my maps' }).click();
	await expect(page.getByRole('toolbar', { name: 'Map tools' })).toBeVisible();
	await expect(page.getByLabel('Name', { exact: true }).first()).toHaveValue('Original map (copy)');
	await expect(page.getByTestId('map-check')).toContainText('inside a cloud');      // new maps may not
});

test('a built-in map shows from the game details even on a server without the game-map call', async ({ page }) => {
	await page.route(/\/api\/games\/[0-9a-f]+\/map$/, (r) => r.fulfill({ status: 404, json: { error: 'not found' } }));
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Name').fill('Original look');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('button', { name: 'Show the map' })).toBeVisible();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/details.png` });
	await page.setViewportSize({ width: 390, height: 780 });
	await page.getByRole('button', { name: 'Show the map' }).click();
	const shown = page.getByRole('dialog', { name: /Original/ });
	await expect(shown.locator('[data-star="Draconis"]')).toBeVisible();
	await expect(shown).not.toContainText('guarded');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/map-phone.png` });
});

test('the Show the map button can be read in every look', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Name').fill('Readable');
	await page.getByRole('button', { name: 'Create' }).click();
	const button = page.getByRole('button', { name: 'Show the map' });
	await expect(button).toBeVisible();
	const url = page.url();
	for (const look of ['minimal', 'hitech', 'retro', 'parchment']) {
		await page.goto('/account');
		await page.evaluate((l) => localStorage.setItem('art', l), look);
		await page.goto(url);
		await expect(button).toBeVisible();
		// WCAG contrast of the text with the first solid background behind it
		const r = await button.evaluate((el) => {
			const rgb = (c: string) => (c.match(/[\d.]+/g) || []).map(Number);
			const lum = (c: number[]) => c.slice(0, 3).map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
			let n: Element | null = el, bg = [0, 0, 0, 0];
			while (n && (bg = rgb(getComputedStyle(n).backgroundColor)).length === 4 && bg[3] === 0) n = n.parentElement;
			const [a, b] = [lum(rgb(getComputedStyle(el).color)), lum(bg)].sort((x, y) => y - x);
			return { ratio: (a + 0.05) / (b + 0.05), bg: document.documentElement.style.getPropertyValue('--bg') };
		});
		expect(r.bg.trim()).toBe(ART_SETS.find((a) => a.id === look)!.ui.bg);                // the look is really on
		if (process.env.SF_SHOTS) { console.log(look, r.ratio.toFixed(1)); await page.screenshot({ path: `${process.env.SF_SHOTS}/button-${look}.png` }); }
		expect(r.ratio).toBeGreaterThan(4.5);
	}
});

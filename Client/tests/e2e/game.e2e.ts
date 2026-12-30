import { expect, test } from './fixtures.ts';
import { openDemo, openMore } from './util.ts';

// Step 2 of the new client (R40-2): the game screen, looking only.

test('the game screen shows the map, my fleets and the panels', async ({ page }) => {
	await openDemo(page);
	await expect(page.getByTestId('status')).toContainText('Turn 1 of 44');
	await expect(page.locator('[data-star]')).toHaveCount(54);
	await expect(page.locator('[data-fleet-row]')).toHaveCount(3);
	await expect(page.getByText("Fleet 'Scouts' waiting to enter")).toBeVisible();

	// tap a star: its card opens; tap it again: closed
	await page.locator('[data-star="Alcor"]').click();
	await expect(page.locator('[data-card="Alcor"]')).toContainText('Not explored yet');
	await page.getByRole('button', { name: 'Close' }).click();
	await expect(page.locator('[data-card]')).toHaveCount(0);

	// select a fleet from the list; the map marks it
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	await expect(page.getByRole('button', { name: /Fleet 'Scouts'/ })).toHaveAttribute('aria-pressed', 'true');

	await page.getByRole('tab', { name: 'Research' }).click();
	await expect(page.getByRole('heading', { name: 'Ship speed' })).toBeVisible();
	await openMore(page);
	await expect(page.getByText('0 points')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Players' })).toBeVisible();
	await page.getByRole('tab', { name: 'History' }).click();
	await expect(page.getByText('Nothing yet')).toBeVisible();
	await page.getByRole('tab', { name: 'Fleets' }).click();
});

test('the sections of More start closed, and stay as the player left them', async ({ page }) => {
	await openDemo(page);
	const more = page.getByRole('tab', { name: 'More' }), panel = page.getByRole('tabpanel'), open = panel.locator('details.fold[open]');
	await more.click();
	await expect(panel.locator('details.fold > summary')).toHaveText(['Score', 'Standing orders', 'Players', 'This game']);
	await expect(open).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Resign…' })).toBeHidden();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/more-closed.png` });
	await panel.getByRole('heading', { name: 'Score' }).click();
	await panel.getByRole('heading', { name: 'This game' }).click();
	await expect(page.getByText('0 points')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Resign…' })).toBeVisible();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/more-open.png` });
	await page.getByRole('tab', { name: 'Stars' }).click();
	await more.click();
	await expect(open).toHaveCount(2);
	await panel.getByRole('heading', { name: 'Score' }).click();
	await expect(open).toHaveCount(1);
	await page.getByRole('tab', { name: 'Fleets' }).click();
});

test('forcing the turn moves the game on and the history shows it', async ({ page }) => {
	await openDemo(page);
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: 'Force turn' }).click();
	await expect(page.getByTestId('status')).toContainText('Turn 2 of 44');
	await expect(page.getByRole('status')).toContainText('It is now turn 2');
	await page.getByRole('tab', { name: 'History' }).click();
	await expect(page.getByText(/^Turn 1/)).toBeVisible();
	await page.getByRole('tab', { name: 'Fleets' }).click();
});

test('on a phone the panels are a bottom sheet over the map', async ({ browser }) => {
	const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true });
	const page = await ctx.newPage();
	await openDemo(page);
	const sheet = page.getByRole('complementary', { name: 'Game panels' });
	const box = (await sheet.boundingBox())!;
	expect(box.y).toBeGreaterThan(300);
	expect(box.width).toBe(390);
	await page.locator('[data-star="Sirius"]').tap();
	await expect(page.locator('[data-card="Sirius"]')).toBeVisible();
	await ctx.close();
});

test('the art set changes the map', async ({ page }) => {
	await openDemo(page);
	await page.evaluate(() => localStorage.setItem('art', 'parchment'));
	await page.reload();
	await expect(page.locator('.map')).toHaveCSS('background-color', 'rgb(239, 226, 196)');
	await page.evaluate(() => localStorage.removeItem('art'));
});

test('the Stars tab lists every star, filtered, and opens one on the map', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('tab', { name: 'Stars' }).click();
	await expect(page.locator('[data-star-row]')).toHaveCount(54);
	await expect(page.getByText('54 of 54 stars')).toBeVisible();
	await page.getByRole('button', { name: 'Explored', exact: true }).click();
	await expect(page.getByText('No stars match.')).toBeVisible();
	await page.getByRole('button', { name: 'Not explored' }).click();
	await expect(page.locator('[data-star-row]')).toHaveCount(54);
	await page.locator('[data-star-row="Alcor"]').getByRole('button', { name: 'Alcor' }).click();
	await expect(page.locator('[data-card="Alcor"]')).toBeVisible();
});

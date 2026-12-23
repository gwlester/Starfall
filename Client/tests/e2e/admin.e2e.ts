import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Step 6 of the new client (R40-2): the create form and the admin page.

test('a creator makes a game with a chosen look, starts it, and plays in that look', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.getByRole('link', { name: 'Create a game' }).click();
	await page.getByLabel('Name').fill('Parchment table');
	await page.getByLabel('Players', { exact: true }).selectOption('2');
	await page.getByLabel('Seat 2 kind').selectOption('ai');
	await page.getByLabel('Scenario').selectOption('space_gamer_2');
	await page.getByLabel('Look (art set)').selectOption('parchment');
	await page.getByLabel('Turn time limit').selectOption('');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('heading', { name: 'Parchment table' })).toBeVisible();
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: /Start/ }).click();
	await page.getByRole('link', { name: /Play/ }).first().click();
	await expect(page.getByTestId('status')).toContainText('Turn 1');
	await expect(page.locator('.map')).toHaveCSS('background-color', 'rgb(239, 226, 196)');
});

test('the create form explains what is wrong', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Players', { exact: true }).selectOption('2');
	await page.getByLabel('Seat 1 kind').selectOption('ai');
	await page.getByLabel('Seat 2 kind').selectOption('ai');
	await page.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('alert')).toContainText('open seat for yourself');
});

test('the admin page is for admins only', async ({ page }) => {
	await asDevUser(page, 'player1');
	await expect(page.getByRole('link', { name: 'Admin' })).toHaveCount(0);
	await page.goto('/admin');
	await expect(page.getByText('This page is for admins.')).toBeVisible();
});

test('an admin changes roles, posts an announcement and sees feedback', async ({ page, request }) => {
	await request.post('/api/feedback', { headers: { 'X-Dev-User': 'player2' }, data: { kind: 'idea', text: 'More stars please' } });
	await asDevUser(page, 'player3'); // the tests' seed makes player3 an admin
	await page.getByRole('link', { name: 'Admin' }).click();
	await expect(page.locator('[data-user="player2"]')).toBeVisible();
	await page.getByLabel('player2: view').check();
	await expect(page.getByRole('status')).toContainText('Saved player2.');
	await expect(page.getByLabel('player2: view')).toBeChecked();
	await page.getByLabel('player2: view').uncheck();
	await expect(page.getByLabel('player2: view')).not.toBeChecked();

	await page.getByLabel('Announcement text').fill('Maintenance tonight');
	await page.getByRole('button', { name: 'Add announcement' }).click();
	await expect(page.getByText('showing')).toBeVisible();
	await page.goto('/');
	await expect(page.getByRole('region', { name: 'Announcement' })).toContainText('Maintenance tonight');
	await page.getByRole('region', { name: 'Announcement' }).getByRole('button', { name: 'Dismiss' }).click();

	await page.getByRole('link', { name: 'Admin' }).click();
	await expect(page.getByText('More stars please')).toBeVisible();
	await page.getByRole('button', { name: 'Delete' }).click();
	await expect(page.getByText('No announcements.')).toBeVisible();
});

test('the admin page links back to the games', async ({ page }) => {
	await asDevUser(page, 'player3');
	await page.goto('admin');
	await expect(page.getByRole('heading', { name: 'Users' })).toBeVisible();
	await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Games' }).click();
	await expect(page.locator('[data-game="Demo"]')).toBeVisible();
});

test('admin sections fold, stay folded after a reload, and use the whole window', async ({ page }) => {
	await page.setViewportSize({ width: 1864, height: 1052 });
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	const sections = page.locator('details.sec');
	await expect(sections).toHaveCount(7);
	for (const s of await sections.all()) await expect(s).toHaveAttribute('open', '');
	expect((await page.locator('[data-section="users"] table').boundingBox())!.width).toBeGreaterThan(1800);
	const quick = page.locator('[data-section="quick"]'), button = quick.getByRole('button', { name: 'Make quick games' });
	await expect(button).toBeVisible();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/admin-open.png` });
	for (const id of ['quick', 'maps', 'themes']) await page.locator(`[data-section="${id}"] > summary`).click();
	await expect(button).toBeHidden();
	await page.reload();
	await expect(page.locator('[data-section="users"] table')).toBeVisible();
	await expect(button).toBeHidden();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/admin-folded.png` });
	await quick.locator(':scope > summary').click();
	await expect(button).toBeVisible();
});

test("the announcement calendar goes to the previous month on the left and the next on the right", async ({ page }) => {
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	const start = page.getByLabel('Start', { exact: true });
	await start.fill('2026-12-23T22:15');
	await page.getByRole('button', { name: 'Start: calendar' }).click();
	const cal = page.getByRole('dialog', { name: 'Start: pick a day' });
	const prev = cal.getByRole('button', { name: 'Previous month' }), next = cal.getByRole('button', { name: 'Next month' });
	await expect(cal).toContainText('December 2026');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/calendar.png` });
	expect((await prev.boundingBox())!.x).toBeLessThan((await next.boundingBox())!.x);
	await prev.click();
	await expect(cal).toContainText('November 2026');
	await next.click();
	await next.click();
	await expect(cal).toContainText('January 2027');
	await cal.getByRole('button', { name: /January 4, 2027/ }).click();
	await expect(cal).toHaveCount(0);
	await expect(start).toHaveValue('2027-01-04T22:15');                 // the time stays
	await page.getByRole('button', { name: 'Start: calendar' }).click();
	await page.keyboard.press('Escape');
	await expect(cal).toHaveCount(0);
	await page.getByRole('button', { name: 'Start: calendar' }).click();
	await cal.getByRole('button', { name: 'Clear' }).click();
	await expect(start).toHaveValue('');
});

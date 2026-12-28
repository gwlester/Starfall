import { expect, test } from './fixtures.ts';
import { asDevUser } from './util.ts';

// A game's description: written with the buttons when the game is made, read by others, changed until the start, removed by an admin.
test('a creator describes a game; players read it and hear of changes', async ({ page, browser, request }) => {
	const name = `Described ${Date.now()}`;
	await asDevUser(page, 'player1');
	await page.goto('/create');
	await page.getByLabel('Name', { exact: true }).fill(name);
	const box = page.getByLabel('Description', { exact: true });
	await box.click();
	await page.getByRole('button', { name: 'Heading' }).click();
	await page.keyboard.type('House rules');
	await page.keyboard.press('Enter');
	await page.getByRole('button', { name: 'Bulleted list' }).click();
	await page.keyboard.type('Be kind');
	await page.keyboard.press('Enter');
	await page.getByRole('button', { name: 'One level deeper' }).click();
	await page.keyboard.type('in chat ');
	await page.keyboard.press('Control+b');
	await page.keyboard.type('too');
	await page.keyboard.press('End');
	await page.keyboard.press('Enter');
	await page.getByRole('button', { name: 'One level deeper' }).click();
	await page.keyboard.type('third');
	await expect(box).toHaveValue('## House rules\n- Be kind\n    - in chat **too**\n        - third');
	await page.keyboard.press('Control+z');                                       // the browser's own undo still works
	await expect(box).not.toHaveValue(/third/);
	await box.fill('## House rules\n- Be kind\n    - in chat **too**\n        - third\n\n<img src=x onerror="window.bad=1"> [a](https://x.org)');
	await page.getByRole('button', { name: 'Preview' }).click();
	const seen = page.getByTestId('description-preview');
	await expect(seen.locator('ul ul ul > li')).toHaveText('third');
	await expect(seen.locator('strong')).toHaveText('too');
	await expect(seen.locator('img, a')).toHaveCount(0);
	await page.screenshot({ path: test.info().outputPath('create.png') });
	await page.getByRole('button', { name: 'Write' }).click();
	await page.getByText('Formatting help').click();
	await page.locator('[data-description-editor]').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('help.png') });
	await page.setViewportSize({ width: 390, height: 844 });
	await page.getByText('Formatting help').click();
	await page.locator('#cAbout').scrollIntoViewIfNeeded();
	await page.screenshot({ path: test.info().outputPath('phone.png') });
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
	await page.setViewportSize({ width: 1280, height: 720 });
	await page.getByLabel(/opening purchase/).uncheck();
	await page.getByLabel('Seat 2 kind').selectOption('open');
	await page.getByRole('button', { name: /^Create/ }).click();
	await expect(page).toHaveURL(/\/games\/[0-9a-f]+$/);
	const id = page.url().split('/').pop()!, about = page.locator('[data-description]');
	await expect(about.locator('h4')).toHaveText('House rules');
	expect(await page.evaluate(() => (window as unknown as { bad?: number }).bad)).toBeUndefined();

	const c2 = await browser.newContext(), other = await c2.newPage();
	await asDevUser(other, 'player2');
	const card = other.locator(`[data-game="${name}"]`);
	await expect(card.locator('[data-about]')).toHaveText('House rules');
	await card.getByRole('link', { name: 'Details' }).click();
	await expect(other.locator('[data-description] ul ul ul')).toHaveText('third');
	await expect(other.getByRole('button', { name: /the description/ })).toHaveCount(0);
	await other.getByRole('button', { name: 'Take this seat' }).first().click();
	await expect(other.getByRole('button', { name: 'Leave this game' })).toBeVisible();

	await page.reload();
	await page.getByRole('button', { name: 'Edit the description' }).click();
	const edit = page.getByLabel('Description', { exact: true }), save = page.getByRole('button', { name: 'Save the description' });
	await edit.fill('x'.repeat(2049));
	await expect(page.getByTestId('description-count')).toHaveText('2049 of 2048 characters: too long');
	await expect(save).toBeDisabled();
	await edit.fill('Changed\n\n| Day | Time |\n|---|---|\n| Mon | 8 pm |');
	await page.screenshot({ path: test.info().outputPath('edit.png') });
	await save.click();
	await expect(about.locator('td').first()).toHaveText('Mon');

	await other.goto('/');
	const note = other.locator('.notice', { hasText: `The creator of '${name}' changed its description.` });
	await note.getByRole('link', { name: 'Details' }).click();
	await expect(other.locator('[data-description]')).toContainText('Changed');

	await request.post(`/api/games/${id}/start`, { headers: { 'X-Dev-User': 'player1' }, data: {} });
	await page.reload();
	await expect(about).toContainText('Changed');
	await expect(page.getByRole('button', { name: 'Edit the description' })).toHaveCount(0);
	await other.goto(`/play/${id}`);
	await other.getByRole('button', { name: 'Game settings' }).click();
	await expect(other.locator('[data-description] td').first()).toHaveText('Mon');
	await other.locator('[data-description]').scrollIntoViewIfNeeded();
	await other.screenshot({ path: test.info().outputPath('play.png') });
	await c2.close();

	await asDevUser(page, 'player3');
	await page.goto(`/games/${id}`);
	page.once('dialog', (d) => d.accept());
	await page.getByRole('button', { name: 'Remove the description' }).click();
	await expect(about).toHaveCount(0);
});

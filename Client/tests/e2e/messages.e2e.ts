import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Admins write to one user: a warning, and an answer to feedback.

test('an admin answers feedback and warns a player, who reads both', async ({ page, request }) => {
	const text = `More nebulae please ${Date.now()}`;
	await request.post('/api/feedback', { headers: { 'X-Dev-User': 'player2' }, data: { kind: 'idea', text, context: '' } });
	await page.goto('/');
	await asDevUser(page, 'player3');
	await page.goto('/admin');
	await page.locator('.note', { hasText: text }).getByRole('button', { name: 'Reply…' }).click();
	const dlg = page.getByRole('dialog');
	await expect(dlg).toContainText(text);
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(dlg.getByRole('alert')).toContainText('write something first');
	await dlg.getByLabel('Your message').fill('Good idea, they are coming.');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/reply.png` });
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(page.getByRole('status').first()).toContainText('Sent to player2.');
	await page.getByRole('button', { name: 'Message player2' }).click();
	await dlg.getByLabel('Your message').fill('Please stop insulting people in chat.');
	await dlg.getByLabel('this is a warning about conduct').check();
	await dlg.getByRole('button', { name: 'Send' }).click();
	const log = page.locator('[data-section=messages]');
	await expect(log).toContainText('warning to player2');
	await expect(log.locator('.note').first()).toContainText('not read yet');

	await asDevUser(page, 'player2');
	await page.goto('/maps');
	const mine = page.getByRole('region', { name: 'Message from the admins' });
	await expect(mine).toHaveCount(2);
	await expect(mine.first()).toContainText('Warning from the Starfall admins');
	await expect(mine.last()).toContainText(text);
	await expect(mine.first()).not.toContainText('player3');
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/messages.png` });
	await mine.first().getByRole('button', { name: 'Got it' }).click();
	await mine.first().getByRole('button', { name: 'Got it' }).click();
	await expect(mine).toHaveCount(0);
	await page.goto('/');
	await expect(mine).toHaveCount(0);

	await asDevUser(page, 'player3');
	await page.goto('/admin');
	await expect(log.locator('.note').first()).toContainText('· read');
});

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
	await expect(page.locator('[data-section=feedback] .note', { hasText: text })).toContainText('replied');   // stays until ticked done
	await page.getByRole('button', { name: 'Message player2' }).click();
	await dlg.getByLabel('Your message').fill('Please stop insulting people in chat.');
	await dlg.getByLabel('this is a warning about conduct').check();
	await dlg.getByRole('button', { name: 'Send' }).click();
	const fb = page.locator('[data-section=feedback]'), mineFb = fb.locator('.note', { hasText: text }), pickFb = fb.getByLabel('feedback done or not'), pickReply = fb.getByLabel('feedback replied or not');
	await pickReply.selectOption('unreplied');
	await expect(mineFb).toHaveCount(0);
	await pickReply.selectOption('replied');
	await expect(mineFb).toHaveCount(1);
	await pickFb.selectOption('done');
	await expect(mineFb).toHaveCount(0);
	await pickFb.selectOption('not done');
	await mineFb.getByRole('checkbox', { name: 'done' }).check();
	await expect(mineFb).toHaveCount(0);
	await pickFb.selectOption('all');
	await expect(mineFb).toHaveCount(1);
	await fb.getByLabel('To date', { exact: true }).fill('2020-01-01');
	await expect(mineFb).toHaveCount(0);
	await expect(fb).toContainText('None match.');
	await fb.getByLabel('To date', { exact: true }).fill('');
	await fb.getByLabel('From date', { exact: true }).fill('2020-01-01');
	await expect(mineFb).toHaveCount(1);
	if (process.env.SF_SHOTS) await fb.screenshot({ path: `${process.env.SF_SHOTS}/fbfilters.png` });
	await expect(mineFb).toHaveCSS('opacity', '1');                             // done and replied: not faded, and can be answered again
	await mineFb.getByRole('button', { name: 'Reply…' }).click();
	await dlg.getByLabel('Your message').fill('They are in now.');
	await dlg.getByRole('button', { name: 'Send' }).click();
	await expect(dlg).toHaveCount(0);
	await expect(mineFb.getByRole('checkbox', { name: 'done' })).toBeChecked();
	await fb.getByRole('button', { name: 'Clear filters' }).click();
	await expect(mineFb).toHaveCount(0);
	const log = page.locator('[data-section=messages]');
	await expect(log).toContainText('warning to player2');
	await expect(log.locator('.note').first()).toContainText('not read yet');

	await asDevUser(page, 'player2');
	await page.goto('/maps');
	const mine = page.getByRole('region', { name: 'Message from the admins' });
	await expect(mine).toHaveCount(3);
	await expect(mine.first()).toContainText('They are in now.');
	await mine.first().getByRole('button', { name: 'Got it' }).click();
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

	await request.post('/api/admin/messages', { headers: { 'X-Dev-User': 'player3' }, data: { to: 'player1', text: 'Still unread' } });
	await page.reload();
	const notes = log.locator('.note'), pick = log.getByLabel('messages to show');
	await expect(notes).toHaveCount(4);
	const type = log.getByLabel('type of message');
	for (const [t, n] of [['reply', 2], ['message', 1], ['warning', 1]] as const) {
		await type.selectOption(t);
		await expect(notes).toHaveCount(n);
		await expect(notes.first()).toContainText(`${t} to `);
	}
	await type.selectOption('all');
	await pick.selectOption('unread');
	await expect(notes).toHaveCount(1);
	await expect(notes).toContainText('Still unread');
	await pick.selectOption('read');
	await expect(notes).toHaveCount(3);
	await log.getByRole('button', { name: 'Clear filters' }).click();
	const day = (d: number) => { const t = new Date(Date.now() + d * 86400_000); return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`; };
	const from = log.getByLabel('From date', { exact: true }), to = log.getByLabel('To date', { exact: true });
	await from.fill(day(0));
	await to.fill(day(0));
	await expect(notes).toHaveCount(4);                                       // both days count whole
	if (process.env.SF_SHOTS) await log.screenshot({ path: `${process.env.SF_SHOTS}/filters.png` });
	await from.fill(day(-3));
	await to.fill(day(-1));
	await expect(notes).toHaveCount(0);
	await expect(log).toContainText('None match.');
	await from.fill(day(1));
	await to.fill('');
	await expect(notes).toHaveCount(0);
});

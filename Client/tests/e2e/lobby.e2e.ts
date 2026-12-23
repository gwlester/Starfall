import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Step 1 of the new client (R40-2): sign-in and the lobby.

test('a visitor sees the sign-in page and wrong passwords are refused', async ({ page }) => {
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
	await page.getByLabel('user name', { exact: true }).fill('nobody');
	await page.getByLabel('password', { exact: true }).fill('wrong-password');
	await page.getByRole('button', { name: 'Sign in', exact: true }).click();
	await expect(page.getByRole('alert')).toBeVisible();
});

test('a password can be shown and hidden, and hides again when the form is sent', async ({ page }) => {
	await page.goto('/');
	const field = page.getByLabel('password', { exact: true });
	const eye = page.getByRole('button', { name: 'Show password', exact: true });
	await field.fill('secret-words');
	await expect(field).toHaveAttribute('type', 'password');
	await expect(field).toHaveAttribute('autocomplete', 'current-password');
	await eye.click();
	await expect(field).toHaveAttribute('type', 'text');
	await expect(eye).toHaveAttribute('aria-pressed', 'true');
	await expect(eye).toHaveText('Hide');
	await eye.press('Enter');                                                     // by keyboard too
	await expect(field).toHaveAttribute('type', 'password');
	await eye.click();
	await page.getByLabel('user name', { exact: true }).fill('nobody');
	await page.getByRole('button', { name: 'Sign in', exact: true }).click();
	await expect(field).toHaveAttribute('type', 'password');
	await expect(page.getByLabel('new password', { exact: true })).toHaveAttribute('autocomplete', 'new-password');
});

test('a new account signs up, lands in the lobby, and signs out', async ({ page }) => {
	await page.goto('/');
	await page.getByLabel('new user name').fill('e2e_newbie');
	await page.getByLabel('email').fill('newbie@example.org');
	await page.getByLabel('new password', { exact: true }).fill('a-long-password');
	await page.getByRole('button', { name: 'Create account' }).click();
	await expect(page.getByText('Ask an admin for the creator role')).toBeVisible();
	await expect(page.getByRole('heading', { name: /Open games you can join/ })).toBeVisible();
	await page.getByRole('link', { name: 'Account' }).click();
	await expect(page.getByText('roles: join')).toBeVisible();
	await page.getByRole('button', { name: 'Sign out' }).click();
	await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
});

test('the dev demo game shows in the lobby with its details', async ({ page }) => {
	await asDevUser(page, 'player1');
	await expect(page.getByRole('heading', { name: /Your games \(\d+\)/ })).toBeVisible();
	const demo = page.locator('[data-game="Demo"]').first();
	await expect(demo.getByText('your move')).toBeVisible();
	await demo.getByRole('link', { name: 'Details' }).click();
	await expect(page.getByRole('heading', { name: 'Demo' })).toBeVisible();
	await expect(page.getByText('Seat 1: player1 (you)')).toBeVisible();
	await page.getByRole('link', { name: '← Games' }).click();
	await expect(page.getByRole('heading', { name: /Your games/ })).toBeVisible();
});

test('a player joins an open game with a race and an entry point, then leaves', async ({ page, request }) => {
	const made = await request.post('/api/games', {
		headers: { 'X-Dev-User': 'player1' },
		data: { name: 'Open table', creator_plays: true, seats: [{ kind: 'open' }, { kind: 'open' }] }
	});
	const { id } = await made.json();
	await asDevUser(page, 'player2');
	await page.getByRole('heading', { name: /Open games you can join \(1\)/ }).waitFor();
	await page.getByRole('link', { name: 'Details' }).last().click();
	await expect(page.getByRole('heading', { name: 'Open table' })).toBeVisible();
	await page.getByLabel('race').first().selectOption({ label: 'Alp' });
	await page.getByLabel('entry point').first().selectOption('3');
	await page.getByRole('button', { name: 'Take this seat' }).first().click();
	await expect(page.getByText('player2 (you)')).toBeVisible();
	await expect(page.getByText(/player2 \(you\) · Alp/)).toBeVisible();
	await expect(page.getByText(/· Alp · entry point 3/)).toBeVisible();
	await page.getByRole('button', { name: 'Leave this game' }).click();
	await expect(page.getByRole('button', { name: 'Take this seat' }).first()).toBeVisible();
	expect(id).toBeTruthy();
});

test('the art set and text size can be changed for this device', async ({ page }) => {
	await asDevUser(page, 'player1');
	await page.goto('/account');
	await page.getByLabel('Art set').selectOption('parchment');
	const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
	expect(bg).toBe('rgb(239, 226, 196)');
	await page.getByLabel('Text size').selectOption('1.2');
	expect(await page.evaluate(() => getComputedStyle(document.body).fontSize)).toBe('16.8px');
});

test('a user signs in by user name but others see the display name', async ({ page, request }) => {
	await request.post('/api/games', { headers: { 'X-Dev-User': 'player1' },
		data: { name: 'Invite table', creator_plays: true, seats: [{ kind: 'open' }, { kind: 'invite', invite: 'player2' }] } });
	await asDevUser(page, 'player2');
	await page.goto('account');
	await page.getByLabel('display name').fill('Admiral Two');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByText('Display name changed.')).toBeVisible();
	await expect(page.locator('header')).toContainText('Admiral Two');
	await asDevUser(page, 'player1');
	await page.locator('[data-game="Invite table"]').getByRole('link', { name: 'Details' }).click();
	await expect(page.getByText(/waiting for Admiral Two/)).toBeVisible();
});

import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Passkeys (ToDo 3), with Chrome's virtual authenticator standing in for a phone or fingerprint reader.

test('add a passkey on the Account page, then sign in with it', async ({ page }) => {
	const cdp = await page.context().newCDPSession(page);
	await cdp.send('WebAuthn.enable');
	await cdp.send('WebAuthn.addVirtualAuthenticator', { options: { protocol: 'ctap2', transport: 'internal', hasResidentKey: true, hasUserVerification: true, isUserVerified: true, automaticPresenceSimulation: true } });
	await asDevUser(page, 'player2');
	await page.goto('/account');
	await page.getByLabel('passkey name').fill('test key');
	await page.getByRole('button', { name: 'Add a passkey' }).click();
	await expect(page.getByTestId('passkey-msg')).toContainText('Passkey added');
	await expect(page.locator('[data-passkey="test key"]')).toBeVisible();

	await page.getByLabel('Dev mode: act as a test user').selectOption('');          // back to a real sign-in
	await page.goto('/');
	await page.getByRole('button', { name: 'Sign in with a passkey' }).click();
	await expect(page.locator('header [title="signs in as player2"]')).toBeVisible();
	await expect(page.locator('header [title="signs in as player2"]')).not.toContainText('(dev)');

	await page.goto('/account');
	page.once('dialog', (d) => d.accept());
	await page.locator('[data-passkey="test key"]').getByRole('button', { name: 'Remove' }).click();
	await expect(page.locator('[data-passkey="test key"]')).toHaveCount(0);
});

import { expect, test } from './fixtures.ts';

// Delete my account (R44-7): with the password, then the name is gone.

test('a player deletes their own account', async ({ page }) => {
	const name = 'del' + Date.now().toString(36);
	await page.goto('/');
	await page.getByLabel('new user name').fill(name);
	await page.getByLabel('email').fill(`${name}@example.invalid`);
	await page.getByLabel('new password', { exact: true }).fill('password123');
	await page.getByRole('button', { name: 'Create account' }).click();
	await page.getByRole('link', { name: 'Account', exact: true }).click();
	await page.getByLabel('password to delete the account', { exact: true }).fill('wrong-password');
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: 'Delete my account' }).click();
	await expect(page.getByRole('alert')).toContainText('the password is wrong');
	await page.getByLabel('password to delete the account', { exact: true }).fill('password123');
	await page.getByRole('button', { name: 'Delete my account' }).click();
	await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
	await page.getByLabel('user name', { exact: true }).fill(name);
	await page.getByLabel('password', { exact: true }).fill('password123');
	await page.getByRole('button', { name: 'Sign in', exact: true }).click();
	await expect(page.getByRole('alert')).toContainText('wrong user name or password');
});

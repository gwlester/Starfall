import { expect, test } from '@playwright/test';

// Privacy and license pages (R44-6): anyone can read them, from Help and the sign-in page.

test('a visitor reads the privacy and license pages from Help', async ({ page }) => {
	await page.goto('/help');
	await page.getByRole('link', { name: 'Privacy' }).click();
	await expect(page.getByRole('heading', { name: 'Privacy' })).toBeVisible();
	await expect(page.getByText('deleted after 6 months with no sign-in')).toBeVisible();
	await page.getByRole('link', { name: 'License' }).click();
	await expect(page.getByRole('heading', { name: 'License and credits' })).toBeVisible();
	await expect(page.getByText('MIT License')).toBeVisible();
	await page.goto('/');
	await expect(page.getByRole('link', { name: 'Privacy' })).toBeVisible();
});

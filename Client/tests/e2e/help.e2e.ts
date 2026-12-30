import { expect, test } from './fixtures.ts';
import { asDevUser, openDemo } from './util.ts';

test('help shows each reader only what they may do', async ({ page }) => {
	await page.goto('help');                                             // signed out
	await expect(page.locator('[data-topic="account"]')).toBeAttached();
	await expect(page.locator('[data-topic="dev"]')).toBeAttached();      // this is a test server
	await expect(page.locator('[data-topic="move"]')).toHaveCount(0);
	await expect(page.getByText('Sign in to see help on playing.')).toBeVisible();
	await expect(page.getByTestId('version')).toHaveText(/^\s*Sun Barons version\s*F: \d{8}\.\d{4}\s*H: \d{8}\.\d{4}\s*E: \d{8}\.\d{4}\s*P: \d{8}\.\d{4}\s*$/);

	await asDevUser(page, 'player1');                                    // join + creator
	await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Help' }).click();
	await expect(page.locator('[data-topic="move"]')).toBeAttached();
	await expect(page.locator('[data-topic="create"]')).toBeAttached();
	const playing = page.locator('[data-section="Playing"]');                // sections start closed
	await expect(playing.locator('[data-topic="move"] summary')).toBeHidden();
	await playing.locator(':scope > summary').click();
	await expect(playing.locator('[data-topic="move"] summary')).toBeVisible();
	await playing.locator(':scope > summary').click();
	await expect(playing.locator('[data-topic="move"] summary')).toBeHidden();
	await expect(page.locator('[data-topic="admin-users"]')).toHaveCount(0);

	await asDevUser(page, 'player3');                                    // an admin in the test database
	await page.goto('help');
	await expect(page.locator('[data-topic="admin-users"]')).toBeAttached();
	await page.getByLabel('Search help').fill('reset password');
	await expect(page.locator('[data-topic]')).toHaveCount(1);
	await expect(page.locator('[data-topic="admin-users"]')).toContainText('temporary password');
});

test('the ? button in a game opens help about playing', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: 'Help' }).click();
	const dlg = page.getByRole('dialog', { name: 'Help' });
	await expect(dlg.locator('[data-topic="colonize"]')).toBeAttached();
	await expect(dlg.locator('[data-topic="create"]')).toHaveCount(0);         // not about playing
	await expect(dlg.locator('[data-topic="capital"]')).toHaveCount(0);        // the demo has no Capture the Flag
	await dlg.locator('[data-section="Playing"] > summary').click();
	await dlg.locator('[data-topic="move"] summary').click();
	await expect(dlg.locator('[data-topic="move"] .body')).toContainText('Stop here');
	await dlg.getByRole('button', { name: 'Close' }).click();
	await expect(dlg).toHaveCount(0);
});

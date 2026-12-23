import { expect, test } from '@playwright/test';
import { openDemo } from './util.ts';

// Step 3 of the new client (R40-2, R40-4): fleet orders. Every change saves itself; there is no "Send orders" button.

test('tap a fleet, tap a star, Send here: the move is saved and survives a reload', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	await page.locator('[data-star="Barnard"]').click();
	await page.getByRole('button', { name: "Send 'Scouts' here" }).click();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await expect(page.locator('[data-card="Barnard"]')).toContainText("Fleet 'Scouts' is going here.");
	await expect(page.getByText(/Going to 'Barnard'/)).toBeVisible();

	await page.reload();
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	await expect(page.getByText(/Going to 'Barnard'/)).toBeVisible();
	await page.getByRole('button', { name: 'Stop here' }).click();
	await expect(page.getByText('Holds where it is.')).toBeVisible();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
});

test('right-click on a star sends the selected fleet there', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await page.locator('[data-star="Scorpii"]').click({ button: 'right' });
	await expect(page.getByRole('status')).toContainText("Fleet 'Corvettes' is going to 'Scorpii'");
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
});

test('a move the rules do not allow is refused with the reason', async ({ page }) => {
	await openDemo(page);
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();
	// empty space beyond the map's edge
	const box = (await page.locator('.map svg').boundingBox())!;
	await page.mouse.click(box.x + box.width / 2 + 7, box.y + 12, { button: 'right' });
	await expect(page.getByRole('status')).toContainText('destination is off the map');
});

test('orders made offline wait on the device and are sent later', async ({ page }) => {
	await openDemo(page);
	await page.route('**/orders', (r) => r.abort());
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await page.locator('[data-star="Hamal"]').click({ button: 'right' });
	await expect(page.getByTestId('save')).toHaveText('Offline: orders wait on this device');
	await page.unroute('**/orders');
	await page.reload();
	await expect(page.getByTestId('save')).toHaveText('Orders saved');
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await expect(page.getByText(/Going to 'Hamal'/)).toBeVisible();
});

test('manage fleets: split five transports into a new fleet', async ({ page }) => {
	await openDemo(page);
	await expect(page.locator('[data-fleet-row]')).toHaveCount(3);
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await expect(page.getByText('Colonists land only when the fleet is at a star.')).toBeVisible();
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	const dlg = page.getByRole('dialog');
	await dlg.getByLabel('Ships to move at a time').fill('5');
	await dlg.getByRole('button', { name: '35 transport' }).click();
	await dlg.locator('[data-col="add"]').click();
	await dlg.getByPlaceholder('New fleet name').fill('Settlers');
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await expect(page.getByRole('status')).toContainText('Fleets reorganized.');
	await expect(page.locator('[data-fleet-row]')).toHaveCount(4);
	await expect(page.getByRole('button', { name: /Fleet 'Settlers'/ })).toContainText('5 transport');
});

import { expect, test } from '@playwright/test';
import { asDevUser } from './util.ts';

// Tutorial mode (ToDo 8): the coach says what to do, highlights it, checks each click, and moves on.

test('the tutorial, played through by clicking', async ({ page }) => {
	test.setTimeout(60_000);
	await asDevUser(page, 'player3');
	await page.getByRole('button', { name: 'Learn to play' }).click();
	const coach = page.getByRole('region', { name: 'Tutorial' });
	const at = (id: string) => expect(coach).toHaveAttribute('data-step', id);
	const pick = async (re: RegExp) => {                                       // tapping a selected fleet unselects it
		const b = page.getByRole('button', { name: re });
		if ((await b.getAttribute('aria-pressed')) !== 'true') await b.click();
	};
	await at('welcome');
	await coach.getByRole('button', { name: 'Next' }).click();

	await at('home');
	await expect(page.locator('[data-star="Scorpii"]')).toHaveClass(/tut-hi/);
	await page.locator('[data-star="Kruger"]').click();                         // wrong star: explained
	await expect(coach.getByRole('alert')).toContainText('That is Kruger. Tap Scorpii');
	await page.locator('[data-star="Scorpii"]').click();

	await at('select_scouts');
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await expect(coach.getByRole('alert')).toContainText("That is 'Corvettes'. Tap the fleet of scouts.");
	await page.getByRole('button', { name: /Fleet 'Scouts'/ }).click();

	await at('split');
	await expect(page.locator('[data-manage]')).toHaveClass(/tut-hi/);
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	const dlg = page.getByRole('dialog');
	await dlg.getByLabel('Ships to move at a time').fill('3');
	await dlg.getByRole('button', { name: '6 scout' }).click();
	await dlg.locator('[data-col="add"]').click();
	await dlg.getByRole('button', { name: 'Apply now' }).click();

	await at('scouts_kruger');
	await page.getByRole('button', { name: /Fleet 'Scouts 2'/ }).click();      // 'Scouts' is still selected from before
	await page.locator('[data-star="Hamal"]').click({ button: 'right' });       // wrong star: undone and explained
	await expect(coach.getByRole('alert')).toContainText('Send it to Kruger');
	await page.locator('[data-star="Kruger"]').click({ button: 'right' });

	await at('scouts_hamal');
	await page.locator('[data-star="Hamal"]').click({ button: 'right' });       // same fleet again: refused
	await expect(coach.getByRole('alert')).toContainText('already has its orders');
	await page.getByRole('button', { name: /Fleet 'Scouts' / }).click();
	await page.locator('[data-star="Hamal"]').click({ button: 'right' });

	await at('corvettes');
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await page.locator('[data-star="Barnard"]').click();
	await page.locator('[data-send]').click();
	await at('transports');
	await page.getByRole('button', { name: /Fleet 'Transports'/ }).click();
	await page.locator('[data-star="Barnard"]').click({ button: 'right' });

	await at('end1');
	await expect(page.locator('[data-end]')).toHaveClass(/tut-hi/);
	await page.locator('[data-end]').click();

	await at('history');
	await page.getByRole('tab', { name: 'History' }).click();
	await at('land');
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await pick(/Fleet 'Transports'/);
	await page.locator('[data-colonize]').getByRole('button', { name: 'Colonize' }).click();
	await at('end2');
	await page.locator('[data-end]').click();

	await at('stars');
	await page.getByRole('tab', { name: 'Stars' }).click();
	await at('end3');
	await page.locator('[data-end]').click();

	await at('production');
	const prod = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await prod.getByLabel('Corvettes').fill('2');
	await prod.getByRole('button', { name: 'Submit production' }).click();
	await at('end4');
	await page.locator('[data-end]').click();

	await at('done');
	await coach.getByRole('button', { name: 'Done' }).click();
	await expect(coach).toHaveCount(0);
	await expect(page.locator('.tut-hi')).toHaveCount(0);

	// back in the lobby it can be continued or started again
	await page.getByRole('link', { name: '← Games' }).click();
	await expect(page.getByRole('button', { name: 'Continue the tutorial' })).toBeVisible();
	page.on('dialog', (d) => d.accept());
	await page.getByRole('button', { name: 'Start it again' }).click();
	await at('welcome');
});

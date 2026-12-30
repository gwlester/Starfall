import { expect, test } from './fixtures.ts';
import { asDevUser, openLessons, payFor, unfold } from './util.ts';

// Tutorial mode (ToDo 8): the coach says what to do, highlights it, checks each click, and moves on.

test('the tutorial, played through by clicking', async ({ page }) => {
	test.setTimeout(60_000);
	await asDevUser(page, 'player3');
	await openLessons(page);
	await page.locator('[data-lesson="basics"]').getByRole('button', { name: 'Start' }).click();
	const coach = page.getByRole('region', { name: 'Tutorial' });
	const at = (id: string) => expect(coach).toHaveAttribute('data-step', id);
	const pick = async (re: RegExp) => {                                       // tapping a selected fleet unselects it
		const b = page.getByRole('button', { name: re });
		if ((await b.getAttribute('aria-pressed')) !== 'true') await b.click();
	};
	await at('welcome');
	await coach.getByRole('button', { name: 'Next' }).click();

	await at('map');
	await expect(page.locator('.clouds')).toHaveClass(/tut-hi/);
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
	await page.getByTestId('production').getByRole('button').click();
	const prod = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await unfold(prod);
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
	const row = page.locator('[data-lesson="basics"]');
	await expect(row).toContainText('✓ done');
	await expect(row.getByRole('button', { name: 'Open' })).toBeVisible();
	page.on('dialog', (d) => d.accept());
	await row.getByRole('button', { name: 'Start again' }).click();
	await at('welcome');
});

test('the battles lesson: merge warships, take the outpost, see it held', async ({ page }) => {
	await asDevUser(page, 'player2');
	await openLessons(page);
	await page.locator('[data-lesson="battles"]').getByRole('button', { name: 'Start' }).click();
	const coach = page.getByRole('region', { name: 'Tutorial' });
	const at = (id: string) => expect(coach).toHaveAttribute('data-step', id);
	await expect(coach).toContainText('Battles · step 1 of');
	await coach.getByRole('button', { name: 'Next' }).click();
	await at('select');
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await at('merge');
	await page.getByRole('button', { name: 'Manage fleets here…' }).click();
	const dlg = page.getByRole('dialog');
	await dlg.getByRole('button', { name: '1 cruiser' }).click();
	await dlg.locator('[data-col]').filter({ hasText: 'Corvettes' }).click();
	await dlg.getByRole('button', { name: 'Apply now' }).click();
	await at('attack');
	await page.locator('[data-star="Barnard"]').click({ button: 'right' });
	await at('end1');
	await page.locator('[data-end]').click();
	await at('report');
	await page.getByRole('tab', { name: 'History' }).click();
	await expect(page.getByRole('tabpanel')).toContainText('Barnard');
	await at('hold');
	await page.locator('[data-star="Barnard"]').click();
	await at('after');
	await expect(page.locator('[data-card="Barnard"]')).toBeVisible();
	await coach.getByRole('button', { name: 'Next' }).click();
	await coach.getByRole('button', { name: 'Done' }).click();
	await expect(coach).toHaveCount(0);
});

test('the research lesson: pay for Speed 4 at production and move faster', async ({ page }) => {
	await asDevUser(page, 'player2');
	await openLessons(page);
	await page.locator('[data-lesson="research"]').getByRole('button', { name: 'Start' }).click();
	const coach = page.getByRole('region', { name: 'Tutorial' });
	const at = (id: string) => expect(coach).toHaveAttribute('data-step', id);
	await expect(page.getByTestId('status')).toContainText('Turn 4');
	await coach.getByRole('button', { name: 'Next' }).click();
	const prod = page.getByRole('dialog', { name: /Production at the end of turn 4/ });
	await expect(prod).toHaveCount(0);                                         // in a lesson the coach says when to open it
	await at('tracks');
	await page.getByRole('tab', { name: 'Research' }).click();
	await at('pay');
	await page.getByTestId('production').getByRole('button').click();
	await unfold(prod);
	await payFor(prod, 'speed_4', 20);
	await prod.getByRole('button', { name: 'Submit production' }).click();
	await expect(coach.getByRole('alert')).toContainText('at least 30 EDP into speed 4');
	await page.getByTestId('production').getByRole('button').click();
	await prod.getByLabel('EDP for speed 4').fill('30');
	await prod.getByRole('button', { name: 'Submit production' }).click();
	await at('end1');
	await page.locator('[data-end]').click();
	await at('result');
	await expect(page.getByTestId('status')).toContainText('speed 4');
});

test('the standing orders lesson: empire and fleet orders, a probe that pulls back', async ({ page }) => {
	await asDevUser(page, 'player2');
	await openLessons(page);
	await page.locator('[data-lesson="standing"]').getByRole('button', { name: 'Start' }).click();
	const coach = page.getByRole('region', { name: 'Tutorial' });
	const at = (id: string) => expect(coach).toHaveAttribute('data-step', id);
	await coach.getByRole('button', { name: 'Next' }).click();
	await at('open');
	await page.getByRole('tab', { name: 'More' }).click();
	await at('empire');
	const panel = page.getByRole('tabpanel');
	await panel.getByRole('heading', { name: 'Standing orders' }).click();         // as the coach says: the sections start closed
	await panel.getByLabel('Withdraw').selectOption('rounds');
	await panel.getByLabel('N', { exact: true }).fill('1');
	await panel.getByRole('button', { name: 'Use these orders' }).click();
	await at('select');
	await page.getByRole('tab', { name: 'Fleets' }).click();
	await page.getByRole('button', { name: /Fleet 'Corvettes'/ }).click();
	await at('fleet');
	const box = page.locator('[data-fleet-standing]');
	await box.locator('summary').click();
	await box.getByLabel('In battle').selectOption('weakest');
	await box.getByRole('button', { name: 'Use for this fleet' }).click();
	await at('go');
	await page.locator('[data-star="Barnard"]').click({ button: 'right' });
	await at('end1');
	await page.locator('[data-end]').click();
	await at('report');
	await page.getByRole('tab', { name: 'History' }).click();
	await at('done');
	await expect(page.getByRole('tabpanel')).toContainText(/withdr/i);
});

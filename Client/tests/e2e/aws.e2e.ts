import { expect, test, type Page } from './fixtures.ts';
import { TERMS_VERSION } from '../../src/lib/terms.ts';

// The AWS screens (ToDo 6, 7) on a dev server started with STARFALL_MODE=aws: subscription rules apply, Cognito is
// offline (the dev users sign in).
const base = process.env.SF_E2E_AWS!;
test.use({ baseURL: base });

async function as(page: Page, user: string) {
	await page.request.post(`${base}/api/me/terms`, { headers: { 'X-Dev-User': user }, data: { version: TERMS_VERSION } });
	await page.goto('/');
	await page.getByLabel('Dev mode: act as a test user').selectOption(user);
	await expect(page.locator(`header [title="signs in as ${user}"]`)).toContainText('(dev)');
}
const seats = [{ kind: 'open' }, { kind: 'ai', ai_level: 'cowardly' }];

test('signed out: the sign-in goes to Cognito, and the Subscribe page says what is coming', async ({ page }) => {
	await page.goto('/');
	await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Create an account' })).toBeVisible();
	await expect(page.getByLabel('user name', { exact: true })).toHaveCount(0); // no password form of ours
	await page.goto('/subscribe');
	await expect(page.getByRole('heading', { name: 'Subscriptions are coming soon' })).toBeVisible();
	await expect(page.getByText('Real-time games')).toBeVisible();
	await expect(page.getByRole('button', { name: /subscribe/i })).toHaveCount(0);
});

test('a new player agrees to the terms before anything else', async ({ page, request }) => {
	await page.goto('/');
	await page.getByRole('link', { name: 'Terms of service', exact: true }).click();                       // readable before signing up
	await expect(page.getByText('for any reason or for no reason')).toBeVisible();
	await page.goto('/');
	await page.getByLabel('Dev mode: act as a test user').selectOption('player2');
	await expect(page.getByRole('heading', { name: 'Please agree to the terms of service' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Feedback' })).toHaveCount(0);
	const h = { headers: { 'X-Dev-User': 'player2' } };
	expect((await request.get(`${base}/api/games`, h)).status()).toBe(403);
	await page.goto('/create');                                                                       // no way around it
	await expect(page.getByRole('heading', { name: 'Please agree to the terms of service' })).toBeVisible();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/terms.png`, fullPage: true });
	await expect(page.getByRole('button', { name: 'Continue' })).toBeDisabled();
	await page.getByRole('checkbox', { name: /at least 13 years old/ }).check();
	await page.getByRole('button', { name: 'Continue' }).click();
	await expect(page.getByRole('heading', { name: 'Please agree to the terms of service' })).toHaveCount(0);
	expect((await request.get(`${base}/api/games`, h)).status()).toBe(200);
	await page.goto('/');
	await expect(page.getByText('Free account: one new game a week')).toBeVisible();
	await as(page, 'player3');
	await page.goto('/admin');
	await expect(page.locator('tr[data-user=player2]')).toContainText(/(127\.0\.0\.1|::1)/);                  // who agreed, when and from where
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/agreed.png` });
});

test('a free account: one game a week, then the buttons wait and the server refuses with the popup', async ({ page, request }) => {
	await as(page, 'player2');
	await expect(page.getByText('Free account: one new game a week')).toBeVisible();
	await expect(page.getByLabel('AIs in a quick solo game').locator('option')).toHaveCount(3);
	const h = { headers: { 'X-Dev-User': 'player2' } };
	expect((await (await request.post(`${base}/api/games`, { ...h, data: { name: 'Week 1', creator_plays: true, seats } })).json()).ok).toBe(true);
	await page.reload();
	await expect(page.getByTestId('next-free')).toContainText('Your next free game:');
	await expect(page.getByRole('button', { name: 'Create a game' })).toBeDisabled();
	await expect(page.getByRole('button', { name: 'Quick solo game' })).toBeDisabled();
	await page.goto('/account');
	await expect(page.getByTestId('plan')).toContainText('your next free game');
	await as(page, 'player1');                       // made the dev server's demo game: at the limit already
	await expect(page.getByTestId('next-free')).toBeVisible();
	await page.goto('/maps');
	await expect(page.getByTestId('free-limits')).toContainText('needs a subscription');
});

test('joining a real-time game without a subscription opens the popup', async ({ page, request }) => {
	const admin = { headers: { 'X-Dev-User': 'player3' } };
	await request.post(`${base}/api/me/terms`, { ...admin, data: { version: TERMS_VERSION } });
	const made = await (await request.post(`${base}/api/admin/quick`, { ...admin, data: { time_limit: 'm5', games: [{ players: 2, map_id: 'original' }] } })).json();
	expect(made.ok).toBe(true);
	await as(page, 'player2');
	await page.goto(`/games/${made.made[0]}`);
	await page.getByRole('button', { name: 'Take this seat' }).first().click();
	const dlg = page.getByRole('dialog', { name: 'A subscription is needed' });
	await expect(dlg).toContainText('Real-time games needs a subscription');
	await dlg.getByRole('button', { name: 'About subscriptions' }).click();
	await expect(page).toHaveURL(/\/subscribe$/);
});

test('an admin gives a subscription by hand, and the limits go', async ({ page }) => {
	await as(page, 'player2');                       // makes the account
	await as(page, 'player3');
	await page.goto('/admin');
	const d = new Date(Date.now() + 30 * 86400_000).toISOString().slice(0, 10);
	await page.getByLabel('player2: subscribed until', { exact: true }).fill(d);
	await page.getByLabel('player2: subscribed until', { exact: true }).dispatchEvent('change');
	await expect(page.getByRole('status').first()).toContainText('Saved player2');
	await expect(page.getByRole('heading', { name: 'Games kept open' })).toBeVisible();
	await as(page, 'player2');
	await expect(page.getByLabel('AIs in a quick solo game').locator('option')).toHaveCount(7);
	await page.goto('/account');
	await expect(page.getByTestId('plan')).toContainText('Subscribed until');
	await page.goto('/create');
	await expect(page.getByTestId('free-limits')).toHaveCount(0);
	await expect(page.getByLabel('Turn time limit').locator('option', { hasText: 'minute' })).toHaveCount(6);
});

test('the subscription date uses the same calendar, whole even inside the scrolling table', async ({ page }) => {
	await as(page, 'player1');
	await as(page, 'player3');
	await page.setViewportSize({ width: 700, height: 800 });                 // the users table scrolls sideways
	await page.goto('/admin');
	const field = page.getByLabel('player1: subscribed until', { exact: true });
	const open = page.getByRole('button', { name: 'player1: subscribed until: calendar' });
	const cal = page.getByRole('dialog', { name: 'player1: subscribed until: pick a day' });
	await open.scrollIntoViewIfNeeded();
	await open.click();
	if (process.env.SF_SHOTS) await page.screenshot({ path: `${process.env.SF_SHOTS}/calendar-sub.png` });
	for (const n of ['Previous month', 'Next month', 'Clear', 'Today']) await expect(cal.getByRole('button', { name: n })).toBeInViewport({ ratio: 1 });
	await cal.getByRole('button', { name: 'Next month' }).click();
	await cal.locator('.day').nth(14).click();
	await expect(page.getByRole('status').first()).toContainText('Saved player1');
	await expect(field).toHaveValue(/-15$/);
	await page.reload();
	await expect(field).toHaveValue(/-15$/);                                 // it was saved
	await open.click();
	await cal.getByRole('button', { name: 'Clear' }).click();
	await expect(page.getByRole('status').first()).toContainText('Saved player1');
	await page.reload();
	await expect(open).toBeVisible();
	await expect(field).toHaveValue('');
});

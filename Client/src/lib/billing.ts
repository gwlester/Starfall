// Buying a subscription (ToDo 7a): FastSpring's popup checkout, then the billing Lambda ties the order to the player.
// The server says what is on sale (`plan.billing`); FastSpring's script is loaded only when the Subscribe page needs it.
import { fresh } from './cognito';
import { token } from './session';

export type Sale = { url: string; store: string; product: string; price: string; player: string };
type Order = { id?: string } | null;
type Builder = { push: (x: object) => void };
type Shop = { fastspring?: { builder?: Builder }; starfallOrder?: (o: Order) => void };

const SCRIPT = 'https://sbl.onfastspring.com/sbl/1.0.10/fastspring-builder.min.js';
let loading: Promise<Builder> | null = null;

function shop(store: string): Promise<Builder> {
	return (loading ||= new Promise<Builder>((ok, no) => {
		const s = document.createElement('script');
		s.id = 'fsc-api';                                      // the script finds its own settings by this id
		s.src = SCRIPT;
		s.setAttribute('data-storefront', store);
		s.setAttribute('data-popup-closed', 'starfallOrder');
		const fail = () => {
			loading = null;
			s.remove();
			no(new Error('The checkout could not be loaded. A content blocker may be stopping it (onfastspring.com).'));
		};
		s.onload = () => {
			const b = (window as Shop).fastspring?.builder;
			if (b) ok(b);
			else fail();
		};
		s.onerror = fail;
		document.head.append(s);
	}));
}

/** Open the checkout. The order's id once paid; null when the player closed it without buying. */
export async function checkout(sale: Sale): Promise<string | null> {
	const b = await shop(sale.store);
	return new Promise((done) => {
		(window as Shop).starfallOrder = (o) => done(o?.id || null);
		// the tag ties the order to the player even if this page is closed before `claim`
		b.push({ reset: true, products: [{ path: sale.product, quantity: 1 }], tags: { starfall_user: sale.player }, checkout: true });
	});
}

/** Tell the billing Lambda whose order it is. True: done; false: not yet (FastSpring's own message will do it). */
export async function claim(sale: Sale, order: string, tries = 4, wait = 2000): Promise<boolean> {
	for (let i = 0; i < tries; i++) {
		if (i) await new Promise((r) => setTimeout(r, wait));
		try {
			await fresh();
			const r = await fetch(sale.url, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token()}` },
				body: JSON.stringify({ order }) });
			if (r.ok) return true;
		} catch {
			// the network: try again
		}
	}
	return false;
}

/** FastSpring's own page to cancel, change the card or see receipts. */
export const accountPage = (sale: Sale): string => `https://${sale.store.split('/')[0]}/account`;

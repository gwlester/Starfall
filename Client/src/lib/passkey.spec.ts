import { describe, expect, it } from 'vitest';
import { b64, creationOptions, unb64 } from './passkey.ts';

describe('passkey helpers', () => {
	it('base64url round trip, no padding', () => {
		const bytes = new Uint8Array([0, 255, 62, 63, 1, 2, 3]);
		const s = b64(bytes);
		expect(s).not.toMatch(/[+/=]/);
		expect([...unb64(s)]).toEqual([...bytes]);
	});
	it('turns the server options into binary where WebAuthn wants it', () => {
		const o = creationOptions({ challenge: 'AAEC', user: { id: 'AwQ', name: 'ann' }, excludeCredentials: [{ id: 'BQY', type: 'public-key' }] });
		expect([...(o.challenge as Uint8Array)]).toEqual([0, 1, 2]);
		expect([...(o.user.id as Uint8Array)]).toEqual([3, 4]);
		expect([...(o.excludeCredentials![0].id as Uint8Array)]).toEqual([5, 6]);
	});
});

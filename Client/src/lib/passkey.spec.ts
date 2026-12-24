import { describe, expect, it } from 'vitest';
import { b64, creationOptions, credentialJson, passkeyError, passkeysHere, requestOptions, unb64 } from './passkey.ts';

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

describe('the browser answers', () => {
	const bin = (...n: number[]) => new Uint8Array(n).buffer;
	it('are sent as text', () => {
		const made = credentialJson({ id: 'x', rawId: bin(1), type: 'public-key', getClientExtensionResults: () => ({ a: 1 }),
			response: { clientDataJSON: bin(2), attestationObject: bin(3), getTransports: () => ['internal'] } } as never);
		expect(made).toMatchObject({ id: 'x', rawId: 'AQ', response: { attestationObject: 'Aw', transports: ['internal'] }, clientExtensionResults: { a: 1 } });
		const old = credentialJson({ id: 'x', rawId: bin(1), type: 'public-key', response: { clientDataJSON: bin(2), attestationObject: bin(3) } } as never);
		expect(old).toMatchObject({ response: { transports: [] }, clientExtensionResults: {} });
		const used = { clientDataJSON: bin(2), authenticatorData: bin(4), signature: bin(5) };
		expect(credentialJson({ id: 'x', rawId: bin(1), type: 'k', response: used } as never).response).toEqual({ clientDataJSON: 'Ag', authenticatorData: 'BA', signature: 'BQ' });
		expect(credentialJson({ id: 'x', rawId: bin(1), type: 'k', response: { ...used, userHandle: bin(6) } } as never).response.userHandle).toBe('Bg');
	});
	it('are asked for with or without a list of passkeys', () => {
		expect(requestOptions({ challenge: 'AAEC' }).allowCredentials).toEqual([]);
		expect(requestOptions({ challenge: 'AAEC', allowCredentials: [{ id: 'BQY' }] }).allowCredentials!.length).toBe(1);
		expect(creationOptions({ challenge: 'AAEC', user: { id: 'AwQ' } }).excludeCredentials).toEqual([]);
		expect(passkeysHere()).toBe(false);
	});
	it('that refuse are explained', () => {
		expect(passkeyError({ name: 'NotAllowedError' })).toContain('cancelled');
		expect(passkeyError({ name: 'InvalidStateError' })).toContain('already has a passkey');
		expect(passkeyError(new Error('odd'))).toBe('odd');
		expect(passkeyError('plain')).toBe('plain');
	});
});

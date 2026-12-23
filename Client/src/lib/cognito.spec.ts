import { describe, expect, it } from 'vitest';
import { b64url, challenge, expiresAt, idpError } from './cognito';

describe('cognito helpers', () => {
	it('makes the PKCE challenge of RFC 7636 (appendix B)', async () => {
		expect(await challenge('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk')).toBe('E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM');
	});
	it('base64url has no padding or + and /', () => {
		expect(b64url(new Uint8Array([251, 255, 191]))).toBe('-_-_');
	});
	it('reads when a token runs out', () => {
		const body = btoa(JSON.stringify({ exp: 1800000000 })).replace(/=+$/, '');
		expect(expiresAt(`h.${body}.s`)).toBe(1800000000);
		expect(expiresAt('guest-token')).toBe(0);
		expect(expiresAt(null)).toBe(0);
	});
	it("puts Cognito's refusals in plain words", () => {
		expect(idpError({ __type: 'com.amazonaws#NotAuthorizedException' })).toBe('the current password is wrong');
		expect(idpError({ __type: 'LimitExceededException' })).toContain('wait');
		expect(idpError({ message: 'odd' })).toBe('odd');
	});
});

// Passkeys (ToDo 3): the browser side of WebAuthn. The server sends the options as JSON (binary fields in base64url);
// these turn them into what navigator.credentials wants and the answer back into JSON.
type J = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export const b64 = (b: ArrayBuffer | Uint8Array): string => {
	const u = b instanceof Uint8Array ? b : new Uint8Array(b);
	let s = '';
	for (const x of u) s += String.fromCharCode(x);
	return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
};
export const unb64 = (s: string): Uint8Array<ArrayBuffer> => {
	const t = atob(s.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - (s.length % 4)) % 4));
	const out = new Uint8Array(new ArrayBuffer(t.length));
	for (let i = 0; i < t.length; i++) out[i] = t.charCodeAt(i);
	return out;
};

/** This browser can make and use passkeys here (a secure page with WebAuthn). */
export const passkeysHere = (): boolean => typeof window !== 'undefined' && window.isSecureContext && 'PublicKeyCredential' in window;

export function creationOptions(o: J): PublicKeyCredentialCreationOptions {
	return { ...o, challenge: unb64(o.challenge), user: { ...o.user, id: unb64(o.user.id) },
		excludeCredentials: (o.excludeCredentials || []).map((c: J) => ({ ...c, id: unb64(c.id) })) } as unknown as PublicKeyCredentialCreationOptions;
}
export function requestOptions(o: J): PublicKeyCredentialRequestOptions {
	return { ...o, challenge: unb64(o.challenge), allowCredentials: (o.allowCredentials || []).map((c: J) => ({ ...c, id: unb64(c.id) })) } as PublicKeyCredentialRequestOptions;
}

export function credentialJson(c: PublicKeyCredential): J {
	const r = c.response as AuthenticatorAttestationResponse & AuthenticatorAssertionResponse;
	const response: J = { clientDataJSON: b64(r.clientDataJSON) };
	if ('attestationObject' in r && r.attestationObject) {
		response.attestationObject = b64(r.attestationObject);
		response.transports = r.getTransports?.() || [];
	} else {
		response.authenticatorData = b64(r.authenticatorData);
		response.signature = b64(r.signature);
		if (r.userHandle) response.userHandle = b64(r.userHandle);
	}
	return { id: c.id, rawId: b64(c.rawId), type: c.type, response, clientExtensionResults: c.getClientExtensionResults?.() || {} };
}

/** A browser's refusal in plain words (the person closed the prompt, or there is no passkey for this site). */
export function passkeyError(e: unknown): string {
	const n = (e as Error)?.name;
	if (n === 'NotAllowedError') return 'cancelled, or no passkey for this site on this device';
	if (n === 'InvalidStateError') return 'this device already has a passkey for your account';
	return (e as Error)?.message || String(e);
}

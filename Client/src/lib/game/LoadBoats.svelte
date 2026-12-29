<script lang="ts">
	// A carrier with room is about to leave a star where more patrol boats of mine are: take them along?
	import type { Game } from './game.svelte.ts';
	import { plural } from './text.ts';
	import Ask from '#lib/components/Ask.svelte';

	let { g }: { g: Game } = $props();
	const a = $derived(g.leaving!);
	const n = $derived(Math.min(a.room, a.spare));
	let busy = $state(false), error = $state('');
	async function load() {
		busy = true;
		error = (await g.loadAndSend()) || '';
		busy = false;
	}
</script>

<Ask title={a.aboard ? 'Send the carrier with room to spare?' : 'Send the carrier empty?'} {busy} {error} onclose={() => (g.leaving = null)}
	answers={[{ say: `Load ${n} and send`, run: load }, { say: a.aboard ? `Send with ${a.aboard}` : 'Send it empty', run: () => g.sendAsIs() }]}>
	Fleet '{a.name}' {a.aboard ? `has ${plural(a.aboard, 'patrol boat')} aboard and room for ${a.room} more` : `has no patrol boats aboard, and room for ${a.room}`}. You have {plural(a.spare, 'other patrol boat')} at '{a.star}'.
</Ask>

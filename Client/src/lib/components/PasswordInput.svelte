<script lang="ts">
	// A password field with a Show / Hide button (ToDo 10). It hides again when its form is sent, and when the page
	// changes (the component goes away). The field keeps its autocomplete, so password managers still work.
	let { value = $bindable(''), label, placeholder = '', autocomplete = 'current-password' }: {
		value?: string; label: string; placeholder?: string; autocomplete?: 'current-password' | 'new-password';
	} = $props();
	let shown = $state(false);
	let input: HTMLInputElement;

	$effect(() => {
		const form = input.form;
		if (!form) return;
		const hide = () => (shown = false);
		form.addEventListener('submit', hide);
		return () => form.removeEventListener('submit', hide);
	});
</script>

<span class="pw">
	<input bind:this={input} bind:value type={shown ? 'text' : 'password'} {placeholder} {autocomplete} aria-label={label}
		autocapitalize="off" spellcheck="false" />
	<button type="button" class="eye" aria-pressed={shown} aria-label={`Show ${label}`}
		title={shown ? 'Hide password' : 'Show password'} onclick={() => (shown = !shown)}>{shown ? 'Hide' : 'Show'}</button>
</span>

<style>
	.pw { display: inline-flex; align-items: stretch; gap: 0.25rem; max-width: 100%; }
	.pw input { min-width: 0; flex: 1; }
	.eye { min-width: 4.5em; }
</style>

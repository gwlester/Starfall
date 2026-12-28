<script lang="ts">
	// Writes a game's description in Markdown: buttons that put the signs, a preview, how many characters are left, and a short help.
	import { MOST, count, enter, indent, prefix, wrap, type Change } from '#lib/markdown.ts';
	import Markdown from './Markdown.svelte';

	let { value = $bindable(''), id = 'description' }: { value?: string; id?: string } = $props();
	let preview = $state(false), box = $state<HTMLTextAreaElement>();
	const n = $derived(count(value));

	/** Through the browser's own typing, so that Undo takes it back. */
	function apply(c: Change | null) {
		if (!c || !box) return;
		box.focus();
		box.setSelectionRange(c.from, c.to);
		if (!document.execCommand(c.put ? 'insertText' : 'delete', false, c.put)) box.setRangeText(c.put, c.from, c.to, 'end');
		value = box.value;
		box.setSelectionRange(c.start, c.end);
	}
	const at = () => [box!.value, box!.selectionStart, box!.selectionEnd] as const;
	const TOOLS: [string, string, () => Change][] = [
		['Bold', 'B', () => wrap(...at(), '**')], ['Italic', 'I', () => wrap(...at(), '*')], ['Heading', 'H', () => prefix(...at(), 'heading')],
		['Bulleted list', '•', () => prefix(...at(), 'bullet')], ['Numbered list', '1.', () => prefix(...at(), 'number')],
		['One level deeper', '→', () => indent(...at(), 1)], ['One level back', '←', () => indent(...at(), -1)], ['Quote', '❝', () => prefix(...at(), 'quote')]
	];
	function key(e: KeyboardEvent) {
		if (e.isComposing) return;
		const k = e.key.toLowerCase();
		const c = e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey ? enter(...at())
			: (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (k === 'b' || k === 'i') ? wrap(...at(), k === 'b' ? '**' : '*') : null;
		if (c) { e.preventDefault(); apply(c); }
	}
</script>

<div class="ed" data-description-editor>
	<div class="bar">
		<div class="tools" role="toolbar" aria-label="Formatting">
			{#each TOOLS as [name, sign, make] (name)}<button type="button" title={name} aria-label={name} class={sign} disabled={preview} onclick={() => apply(make())}>{sign}</button>{/each}
		</div>
		<button type="button" aria-pressed={preview} onclick={() => (preview = !preview)}>{preview ? 'Write' : 'Preview'}</button>
		<span class={n > MOST ? 'err' : 'muted'} data-testid="description-count" role={n > MOST ? 'alert' : undefined}>{n} of {MOST} characters{n > MOST ? ': too long' : ''}</span>
	</div>
	{#if preview}<div class="see" data-testid="description-preview">{#if value.trim()}<Markdown text={value} />{:else}<span class="muted">Nothing written yet.</span>{/if}</div>
	{:else}<textarea {id} bind:this={box} bind:value onkeydown={key} rows="10" aria-label="Description"></textarea>{/if}
	<details><summary>Formatting help</summary>
		<table><thead><tr><th>You type</th><th>You get</th></tr></thead><tbody>
			<tr><td><pre>**bold**  *italic*  ~~struck out~~</pre></td><td><b>bold</b> <i>italic</i> <s>struck out</s></td></tr>
			<tr><td><pre># Title
## Smaller title</pre></td><td>Headings</td></tr>
			<tr><td><pre>- first
- second
    - second level
        - third level</pre></td><td><ul><li>first</li><li>second<ul><li>second level<ul><li>third level</li></ul></li></ul></li></ul></td></tr>
			<tr><td><pre>1. first
2. second
    - with a point</pre></td><td><ol><li>first</li><li>second<ul><li>with a point</li></ul></li></ol></td></tr>
			<tr><td><pre>&gt; quoted</pre></td><td>A quote</td></tr>
			<tr><td><pre>| Day | Time |
|-----|------|
| Mon | 8 pm |</pre></td><td>A table</td></tr>
			<tr><td><pre>---</pre></td><td>A line across</td></tr>
			<tr><td><pre>\*not italic\*</pre></td><td>*not italic*</td></tr>
		</tbody></table>
		<p class="muted">Four spaces put an item one level deeper; the → and ← buttons do it for you. An empty line begins a new paragraph. Links, pictures and HTML are shown as plain text.</p>
	</details>
</div>

<style>
	.ed { display: grid; gap: 6px; min-width: 0; width: 100%; max-width: 48rem; }
	.bar, .tools { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
	.tools { gap: 3px; }
	.tools button { min-width: 34px; padding: 4px 8px; }
	.B { font-weight: 700; } .I { font-style: italic; }
	textarea { width: 100%; resize: vertical; font-family: ui-monospace, monospace; tab-size: 4; }
	.see { border: 1px solid var(--border); border-radius: 6px; padding: 10px; min-height: 12em; }
	summary { cursor: pointer; }
	td, th { border: 1px solid var(--border); padding: 4px 8px; text-align: left; vertical-align: top; }
	table { border-collapse: collapse; margin: 6px 0; }
	pre { margin: 0; white-space: pre-wrap; }
	td :is(ul, ol) { margin: 0; padding-left: 20px; }
</style>

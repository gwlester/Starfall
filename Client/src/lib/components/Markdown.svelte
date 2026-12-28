<script lang="ts">
	// A game's description, formatted. Svelte makes the elements and escapes every text: nothing a player wrote is taken as HTML.
	import { parse, type Block, type Inline } from '#lib/markdown.ts';

	let { text }: { text: string } = $props();
	const all = $derived(parse(text));
</script>

{#snippet words(of: Inline[])}{#each of as x, i (i)}{#if x.t === 'text'}{x.text}{:else if x.t === 'br'}<br />{:else if x.t === 'b'}<strong>{@render words(x.of)}</strong>{:else if x.t === 'i'}<em>{@render words(x.of)}</em>{:else}<s>{@render words(x.of)}</s>{/if}{/each}{/snippet}

{#snippet show(of: Block[])}
	{#each of as b, i (i)}
		{#if b.t === 'h'}<svelte:element this={'h' + Math.min(6, b.level + 2)} class="h{b.level}">{@render words(b.of)}</svelte:element>
		{:else if b.t === 'p'}<p>{@render words(b.of)}</p>
		{:else if b.t === 'hr'}<hr />
		{:else if b.t === 'quote'}<blockquote>{@render show(b.of)}</blockquote>
		{:else if b.t === 'table'}
			<div class="wide"><table><thead><tr>{#each b.head as c, k (k)}<th style:text-align={b.align[k]}>{@render words(c)}</th>{/each}</tr></thead>
				<tbody>{#each b.rows as r, j (j)}<tr>{#each r as c, k (k)}<td style:text-align={b.align[k]}>{@render words(c)}</td>{/each}</tr>{/each}</tbody></table></div>
		{:else}
			<svelte:element this={b.ordered ? 'ol' : 'ul'} start={b.ordered && b.start !== 1 ? b.start : undefined}>
				{#each b.items as it, j (j)}<li>{@render words(it.text)}{@render show(it.of)}</li>{/each}
			</svelte:element>
		{/if}
	{/each}
{/snippet}

<div class="md" dir="auto">{@render show(all)}</div>

<style>
	.md { overflow-wrap: anywhere; max-width: 48rem; }
	.md > :global(:first-child) { margin-top: 0; }
	.md > :global(:last-child) { margin-bottom: 0; }
	p, ul, ol, blockquote, .wide { margin: 8px 0; }
	li :is(ul, ol) { margin: 2px 0; }
	ul, ol { padding-left: 24px; }
	:is(h3, h4, h5, h6) { margin: 14px 0 6px; font-size: 1em; line-height: 1.3; }
	.h1 { font-size: 1.4em; } .h2 { font-size: 1.22em; } .h3 { font-size: 1.1em; }
	blockquote { border-left: 3px solid var(--border); padding-left: 12px; color: var(--muted); }
	hr { border: 0; border-top: 1px solid var(--border); margin: 12px 0; }
	.wide { overflow-x: auto; }
	table { border-collapse: collapse; }
	th, td { border: 1px solid var(--border); padding: 3px 9px; }
</style>

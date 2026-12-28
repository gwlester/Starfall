<script lang="ts">
	// The players invited to a game: a list to add to with the search window, and to take from.
	import PlayerSearch, { playerLabel, type Player } from '#lib/components/PlayerSearch.svelte';

	let { value = $bindable(), most = 30 }: { value: Player[]; most?: number } = $props();
</script>

<div class="who" data-testid="players">
	{#each value as p (p.name)}<span class="chip">{playerLabel(p)} <button type="button" aria-label="Remove {p.display}" onclick={() => (value = value.filter((v) => v.name !== p.name))}>✕</button></span>{/each}
	{#if value.length < most}<PlayerSearch chosen={value} {most} onpick={(add) => (value = [...value, ...add.filter((p) => !value.some((v) => v.name === p.name))])} />{/if}
	{#if !value.length}<span class="muted">nobody yet</span>{/if}
</div>

<style>
	.who { display: flex; flex-wrap: wrap; gap: 6px; margin: 4px 0; align-items: center; }
	.chip { border: 1px solid var(--border); border-radius: 12px; padding: 2px 4px 2px 10px; }
	.chip button { padding: 0 6px; border: 0; background: none; }
</style>

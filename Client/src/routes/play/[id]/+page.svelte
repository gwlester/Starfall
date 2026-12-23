<script lang="ts">
	import { page } from '$app/state';
	import OldPage from '#lib/components/OldPage.svelte';
</script>

<OldPage url={'/game.html?g=' + page.params.id} what="game screen" />

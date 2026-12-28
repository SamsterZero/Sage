<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';

	onMount(() => {
		void goto('/workspaces', { replaceState: true });
	});
</script>

<p class="muted">Redirecting to Workspaces &amp; Clients...</p>

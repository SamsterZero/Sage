<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { appStore } from '$lib/state.svelte';

	onMount(() => {
		const target = appStore.activeProject ? `/projects/${appStore.activeProject.id}` : '/projects';
		void goto(target, { replaceState: true });
	});
</script>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import { cn } from '$lib/utils';

	interface Props {
		class?: string;
		children: Snippet;
	}

	let { class: className, children }: Props = $props();
</script>

<div
	class={cn(
		'rounded-xl border border-slate-800 bg-slate-900/80 p-5 shadow-sm backdrop-blur-xs',
		className
	)}
>
	{@render children()}
</div>

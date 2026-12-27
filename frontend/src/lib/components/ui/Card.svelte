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
		'rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] p-5 shadow-sm',
		className
	)}
>
	{@render children()}
</div>

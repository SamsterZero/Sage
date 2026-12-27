<script lang="ts">
	import type { Snippet } from 'svelte';
	import { cn } from '$lib/utils';

	type Variant = 'default' | 'ok' | 'warn' | 'danger';

	interface Props {
		variant?: Variant;
		class?: string;
		children: Snippet;
	}

	let { variant = 'default', class: className, children }: Props = $props();

	const variantClasses: Record<Variant, string> = {
		default: 'bg-slate-800 text-slate-200 border-slate-700',
		ok: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40',
		warn: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
		danger: 'bg-rose-500/15 text-rose-400 border-rose-500/40'
	};
</script>

<span
	class={cn(
		'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium',
		variantClasses[variant],
		className
	)}
>
	{@render children()}
</span>

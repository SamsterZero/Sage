<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { HTMLButtonAttributes } from 'svelte/elements';
	import { cn } from '$lib/utils';

	type Variant = 'default' | 'secondary' | 'outline' | 'destructive' | 'success' | 'ghost';
	type Size = 'sm' | 'md' | 'lg';

	interface Props extends HTMLButtonAttributes {
		variant?: Variant;
		size?: Size;
		children: Snippet;
	}

	let {
		variant = 'default',
		size = 'md',
		type = 'button',
		class: className,
		children,
		...rest
	}: Props = $props();

	const variantClasses: Record<Variant, string> = {
		default: 'bg-teal-600 text-white hover:bg-teal-500 shadow-xs',
		secondary:
			'bg-[var(--surface-alt)] text-[var(--text)] border border-[var(--border)] hover:bg-[var(--border)]',
		outline:
			'border border-[var(--border)] bg-transparent text-[var(--text)] hover:bg-[var(--surface-alt)]',
		destructive: 'bg-rose-600 text-white hover:bg-rose-500 shadow-xs',
		success: 'bg-emerald-600 text-white hover:bg-emerald-500 shadow-xs',
		ghost:
			'bg-transparent text-[var(--muted)] hover:bg-[var(--surface-alt)] hover:text-[var(--text)]'
	};

	const sizeClasses: Record<Size, string> = {
		sm: 'h-8 px-3 text-xs',
		md: 'h-9 px-4 text-sm',
		lg: 'h-10 px-5 text-sm'
	};
</script>

<button
	{type}
	class={cn(
		'inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors duration-150',
		'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500/80',
		'disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
		variantClasses[variant],
		sizeClasses[size],
		className
	)}
	{...rest}
>
	{@render children()}
</button>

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
		default: 'bg-[var(--surface-alt)] text-[var(--text)] border-[var(--border)]',
		ok: 'bg-[var(--badge-ok-bg)] text-[var(--badge-ok-text)] border-[var(--badge-ok-border)]',
		warn: 'bg-[var(--badge-warn-bg)] text-[var(--badge-warn-text)] border-[var(--badge-warn-border)]',
		danger:
			'bg-[var(--badge-danger-bg)] text-[var(--badge-danger-text)] border-[var(--badge-danger-border)]'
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

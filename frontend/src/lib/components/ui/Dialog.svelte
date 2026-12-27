<script lang="ts">
	import { X } from '@lucide/svelte';
	import { Dialog as DialogPrimitive } from 'bits-ui';
	import type { Snippet } from 'svelte';
	import { cn } from '$lib/utils';

	interface Props {
		open: boolean;
		title: string;
		description?: string;
		class?: string;
		children: Snippet;
	}

	let { open = $bindable(false), title, description, class: className, children }: Props = $props();
</script>

<DialogPrimitive.Root bind:open>
	<DialogPrimitive.Portal>
		<DialogPrimitive.Overlay
			class="fixed inset-0 z-50 bg-slate-950/75 backdrop-blur-xs transition-opacity"
		/>
		<DialogPrimitive.Content
			style="background: var(--surface); border-color: var(--border); color: var(--text);"
			class={cn(
				'fixed top-1/2 left-1/2 z-50 w-[calc(100%-2rem)] max-w-lg max-h-[85vh] overflow-y-auto -translate-x-1/2 -translate-y-1/2',
				'rounded-xl border p-6 shadow-2xl',
				'focus:outline-none',
				className
			)}
		>
			<div class="mb-4 flex items-start justify-between gap-4">
				<div>
					<DialogPrimitive.Title class="text-lg font-semibold text-slate-100">
						{title}
					</DialogPrimitive.Title>
					{#if description}
						<DialogPrimitive.Description class="mt-1 text-sm text-slate-400">
							{description}
						</DialogPrimitive.Description>
					{/if}
				</div>
				<DialogPrimitive.Close
					class="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100 cursor-pointer"
					aria-label="Close dialog"
				>
					<X class="h-4 w-4" />
				</DialogPrimitive.Close>
			</div>
			{@render children()}
		</DialogPrimitive.Content>
	</DialogPrimitive.Portal>
</DialogPrimitive.Root>

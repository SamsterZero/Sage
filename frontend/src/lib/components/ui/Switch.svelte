<script lang="ts">
	import { Switch as SwitchPrimitive } from 'bits-ui';
	import { cn } from '$lib/utils';

	interface Props {
		checked: boolean;
		label: string;
		disabled?: boolean;
		class?: string;
	}

	let {
		checked = $bindable(false),
		label,
		disabled = false,
		class: className
	}: Props = $props();

	const switchId = $props.id();
</script>

<label
	for={switchId}
	class={cn(
		'inline-flex items-center gap-2.5 text-sm font-normal text-[var(--text)] select-none cursor-pointer',
		disabled && 'opacity-50 cursor-not-allowed',
		className
	)}
	style="flex-direction: row;"
>
	<SwitchPrimitive.Root
		id={switchId}
		bind:checked
		{disabled}
		class={cn(
			'peer inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent transition-colors duration-200',
			'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--bg)]',
			checked ? 'bg-teal-500' : 'bg-[var(--border)]'
		)}
	>
		<SwitchPrimitive.Thumb
			class={cn(
				'pointer-events-none block h-5 w-5 rounded-full bg-white shadow-md ring-0 transition-transform duration-200',
				checked ? 'translate-x-5' : 'translate-x-0'
			)}
		/>
	</SwitchPrimitive.Root>
	<span>{label}</span>
</label>

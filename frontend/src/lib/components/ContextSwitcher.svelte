<script lang="ts">
	import { Check, ChevronsUpDown, Search } from '@lucide/svelte';
	import { tick } from 'svelte';
	import { appStore } from '$lib/state.svelte';

	let open = $state(false);
	let search = $state('');
	let triggerEl = $state<HTMLButtonElement | null>(null);
	let popoverEl = $state<HTMLDivElement | null>(null);
	let popoverPos = $state<{ top?: number; bottom?: number; left: number }>({ left: 8 });
	let focusedIndex = $state(-1);

	const workspaceLabel = $derived(
		appStore.activeWorkspace
			? `${appStore.activeWorkspace.name}${
					appStore.activeWorkspace.is_personal &&
					appStore.activeWorkspace.name.toLowerCase() !== 'personal'
						? ' (Personal)'
						: ''
				}`
			: 'No workspace'
	);

	const projectLabel = $derived(appStore.activeProject?.name ?? 'No problems yet');

	const filteredProjects = $derived.by(() => {
		const q = search.trim().toLowerCase();
		if (!q || appStore.projects.length <= 7) return appStore.projects;
		return appStore.projects.filter((p) => p.name.toLowerCase().includes(q));
	});

	async function toggle() {
		open = !open;
		if (open) {
			search = '';
			focusedIndex = -1;
			if (triggerEl) {
				const rect = triggerEl.getBoundingClientRect();
				const left = Math.max(8, rect.left);
				if (rect.bottom + 320 > window.innerHeight) {
					popoverPos = {
						bottom: Math.max(8, window.innerHeight - rect.top + 6),
						left
					};
				} else {
					popoverPos = {
						top: rect.bottom + 6,
						left
					};
				}
			}
			await tick();
		}
	}

	function close() {
		open = false;
		focusedIndex = -1;
	}

	async function selectWorkspace(id: string) {
		appStore.selectWorkspace(id);
		await appStore.refreshContext();
	}

	function selectProject(id: string) {
		appStore.selectProject(id);
		close();
	}

	function handleWindowClick(e: MouseEvent) {
		if (!open) return;
		const target = e.target as Node | null;
		if (target && (triggerEl?.contains(target) || popoverEl?.contains(target))) return;
		close();
	}

	function getOptionButtons(): HTMLButtonElement[] {
		if (!popoverEl) return [];
		return Array.from(popoverEl.querySelectorAll<HTMLButtonElement>('button[role="option"]'));
	}

	function handleKeydown(e: KeyboardEvent) {
		if (!open) return;
		if (e.key === 'Escape') {
			e.preventDefault();
			close();
			triggerEl?.focus();
			return;
		}
		const items = getOptionButtons();
		if (items.length === 0) return;
		if (e.key === 'ArrowDown') {
			e.preventDefault();
			focusedIndex = (focusedIndex + 1) % items.length;
			items[focusedIndex]?.focus();
		} else if (e.key === 'ArrowUp') {
			e.preventDefault();
			focusedIndex = focusedIndex <= 0 ? items.length - 1 : focusedIndex - 1;
			items[focusedIndex]?.focus();
		} else if (e.key === 'Home') {
			e.preventDefault();
			focusedIndex = 0;
			items[0]?.focus();
		} else if (e.key === 'End') {
			e.preventDefault();
			focusedIndex = items.length - 1;
			items[focusedIndex]?.focus();
		}
	}
</script>

<svelte:window onclick={handleWindowClick} onkeydown={handleKeydown} />

<button
	bind:this={triggerEl}
	type="button"
	aria-haspopup="listbox"
	aria-expanded={open}
	title={`${workspaceLabel} — ${projectLabel}`}
	onclick={toggle}
	class="flex min-h-[48px] w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left transition-colors hover:bg-slate-800/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 cursor-pointer"
>
	<span class="min-w-0 flex-1">
		<span class="block truncate text-[11px] leading-tight text-slate-400">{workspaceLabel}</span>
		<span class="block truncate text-sm font-medium leading-snug text-slate-100">
			{projectLabel}
		</span>
	</span>
	<ChevronsUpDown class="h-4 w-4 shrink-0 text-slate-400" />
</button>

{#if open}
	<div
		bind:this={popoverEl}
		role="listbox"
		aria-label="Workspace and Problem switcher"
		style={`${popoverPos.top !== undefined ? `top: ${popoverPos.top}px;` : `bottom: ${popoverPos.bottom ?? 8}px;`} left: ${popoverPos.left}px;`}
		class="fixed z-50 w-80 max-w-[calc(100vw-1rem)] max-h-[70vh] overflow-y-auto rounded-xl border border-slate-700 bg-slate-900 p-2 shadow-2xl"
	>
		<div class="px-2 py-1 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
			Workspaces
		</div>
		<div class="stack" style="gap: 0.15rem;">
			{#each appStore.workspaces as ws (ws.id)}
				<button
					type="button"
					role="option"
					aria-selected={appStore.activeWorkspace?.id === ws.id}
					onclick={() => void selectWorkspace(ws.id)}
					class={[
						'flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors cursor-pointer',
						appStore.activeWorkspace?.id === ws.id
							? 'bg-teal-500/15 text-teal-200'
							: 'text-slate-200 hover:bg-slate-800'
					]}
				>
					<span class="truncate">
						{ws.name}{ws.is_personal && ws.name.toLowerCase() !== 'personal' ? ' (Personal)' : ''}
					</span>
					{#if appStore.activeWorkspace?.id === ws.id}
						<Check class="h-3.5 w-3.5 shrink-0 text-teal-400" />
					{/if}
				</button>
			{/each}
		</div>

		<div class="my-2 border-t border-slate-800"></div>

		<div class="px-2 py-1 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
			Problems
		</div>

		{#if appStore.projects.length > 7}
			<div class="relative mb-1.5 px-1">
				<Search class="pointer-events-none absolute top-2.5 left-3 h-3.5 w-3.5 text-slate-400" />
				<input
					type="search"
					bind:value={search}
					placeholder="Filter problems..."
					style="padding-left: 2rem; font-size: 0.8rem;"
				/>
			</div>
		{/if}

		{#if appStore.projects.length === 0}
			<div class="px-2.5 py-2 text-xs text-slate-400">No problems yet</div>
		{:else if filteredProjects.length === 0}
			<div class="px-2.5 py-2 text-xs text-slate-400">No matching problems</div>
		{:else}
			<div class="stack" style="gap: 0.15rem;">
				{#each filteredProjects as p (p.id)}
					<button
						type="button"
						role="option"
						aria-selected={appStore.activeProject?.id === p.id}
						onclick={() => selectProject(p.id)}
						class={[
							'flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors cursor-pointer',
							appStore.activeProject?.id === p.id
								? 'bg-teal-500/15 text-teal-200'
								: 'text-slate-200 hover:bg-slate-800'
						]}
					>
						<span class="truncate">{p.name}</span>
						{#if appStore.activeProject?.id === p.id}
							<Check class="h-3.5 w-3.5 shrink-0 text-teal-400" />
						{/if}
					</button>
				{/each}
			</div>
		{/if}
	</div>
{/if}

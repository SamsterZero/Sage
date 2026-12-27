<script lang="ts">
	import { Briefcase, Check, ChevronsUpDown, Search } from '@lucide/svelte';
	import { tick } from 'svelte';
	import { appStore } from '$lib/state.svelte';

	let { collapsed = false }: { collapsed?: boolean } = $props();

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

	const clientLabel = $derived(appStore.activeClient?.name ?? 'All clients');

	const filteredClients = $derived.by(() => {
		const q = search.trim().toLowerCase();
		if (!q || appStore.clients.length <= 7) return appStore.clients;
		return appStore.clients.filter((c) => c.name.toLowerCase().includes(q));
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
		appStore.selectClient('');
		await appStore.refreshContext();
	}

	async function selectClient(id: string) {
		appStore.selectClient(id);
		close();
		await appStore.refreshContext();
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
	title={`${workspaceLabel} — ${clientLabel}`}
	onclick={toggle}
	style="background: transparent; border: none;"
	class={[
		'flex min-h-[48px] items-center rounded-lg transition-colors hover:bg-[var(--surface-alt)] focus:outline-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] cursor-pointer',
		collapsed ? 'w-11 justify-center p-2' : 'w-full justify-between gap-2 px-2.5 py-1.5 text-left'
	]}
>
	{#if collapsed}
		<Briefcase class="h-4 w-4 shrink-0 text-[var(--muted)]" />
	{:else}
		<span class="min-w-0 flex-1">
			<span class="block truncate text-[11px] leading-tight text-[var(--muted)]">
				{workspaceLabel}
			</span>
			<span class="block truncate text-sm font-medium leading-snug text-[var(--text)]">
				{clientLabel}
			</span>
		</span>
		<ChevronsUpDown class="h-4 w-4 shrink-0 text-[var(--muted)]" />
	{/if}
</button>

{#if open}
	<div
		bind:this={popoverEl}
		role="listbox"
		aria-label="Workspace and Client switcher"
		style={`${popoverPos.top !== undefined ? `top: ${popoverPos.top}px;` : `bottom: ${popoverPos.bottom ?? 8}px;`} left: ${popoverPos.left}px; background: var(--surface); border-color: var(--border); color: var(--text);`}
		class="fixed z-50 w-80 max-w-[calc(100vw-1rem)] max-h-[70vh] overflow-y-auto rounded-xl border p-2 shadow-2xl"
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
							? 'bg-[var(--nav-active-bg)] text-[var(--nav-active-text)]'
							: 'text-[var(--text)] hover:bg-[var(--surface-alt)]'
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
			Clients
		</div>

		{#if appStore.clients.length > 7}
			<div class="relative mb-1.5 px-1">
				<Search class="pointer-events-none absolute top-2.5 left-3 h-3.5 w-3.5 text-slate-400" />
				<input
					type="search"
					bind:value={search}
					placeholder="Filter clients..."
					style="padding-left: 2rem; font-size: 0.8rem;"
				/>
			</div>
		{/if}

		<div class="stack" style="gap: 0.15rem;">
			<button
				type="button"
				role="option"
				aria-selected={!appStore.selectedClientId}
				onclick={() => void selectClient('')}
				class={[
					'flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors cursor-pointer',
					!appStore.selectedClientId
						? 'bg-[var(--nav-active-bg)] text-[var(--nav-active-text)]'
						: 'text-[var(--text)] hover:bg-[var(--surface-alt)]'
				]}
			>
				<span class="truncate">All clients</span>
				{#if !appStore.selectedClientId}
					<Check class="h-3.5 w-3.5 shrink-0 text-teal-400" />
				{/if}
			</button>

			{#if appStore.clients.length === 0}
				<div class="px-2.5 py-1.5 text-xs text-slate-400">No clients yet</div>
			{:else if filteredClients.length === 0}
				<div class="px-2.5 py-1.5 text-xs text-slate-400">No matching clients</div>
			{:else}
				{#each filteredClients as c (c.id)}
					<button
						type="button"
						role="option"
						aria-selected={appStore.selectedClientId === c.id}
						onclick={() => void selectClient(c.id)}
						class={[
							'flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors cursor-pointer',
							appStore.selectedClientId === c.id
								? 'bg-[var(--nav-active-bg)] text-[var(--nav-active-text)]'
								: 'text-[var(--text)] hover:bg-[var(--surface-alt)]'
						]}
					>
						<span class="truncate">{c.name}</span>
						{#if appStore.selectedClientId === c.id}
							<Check class="h-3.5 w-3.5 shrink-0 text-teal-400" />
						{/if}
					</button>
				{/each}
			{/if}
		</div>
	</div>
{/if}

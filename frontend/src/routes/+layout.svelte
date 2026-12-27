<script lang="ts">
	import '../app.css';
	import {
		FolderKanban,
		Layers,
		LayoutDashboard,
		Moon,
		PanelLeftClose,
		PanelLeftOpen,
		PlusCircle,
		Settings,
		Sparkles,
		Sun,
		Users
	} from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { Toaster } from 'svelte-sonner';
	import { page } from '$app/state';
	import ContextSwitcher from '$lib/components/ContextSwitcher.svelte';
	import NewProblemDialog from '$lib/components/NewProblemDialog.svelte';
	import NewProjectDialog from '$lib/components/NewProjectDialog.svelte';
	import { appStore } from '$lib/state.svelte';

	let { children } = $props();

	const primaryNav = [
		{ href: '/', label: 'Dashboard', icon: LayoutDashboard },
		{ href: '/projects', label: 'Projects', icon: FolderKanban }
	];

	const adminNav = [
		{ href: '/workspaces', label: 'Workspaces', icon: Layers },
		{ href: '/clients', label: 'Clients', icon: Users }
	];

	onMount(() => {
		appStore.applyTheme();
		void appStore.refreshContext();
	});
</script>

<div class={['shell', appStore.sidebarCollapsed && 'collapsed']}>
	<aside class="sidebar">
		<div
			class="brand"
			style={appStore.sidebarCollapsed
				? 'justify-content: center;'
				: 'justify-content: space-between;'}
		>
			{#if appStore.sidebarCollapsed}
				<button
					type="button"
					class="sidebar-icon-btn group relative"
					aria-label="Expand sidebar"
					title="Expand sidebar"
					onclick={() => appStore.toggleSidebar()}
				>
					<Sparkles
						class="h-5 w-5 text-teal-400 transition-opacity duration-150 group-hover:opacity-0 group-focus-visible:opacity-0"
					/>
					<PanelLeftOpen
						class="absolute h-[18px] w-[18px] opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
					/>
				</button>
			{:else}
				<span class="row" style="gap: 0.5rem;">
					<Sparkles class="h-5 w-5 shrink-0 text-teal-400" />
					<span><span class="text-teal-400">SAGE</span> Solver</span>
				</span>
				<button
					type="button"
					class="sidebar-icon-btn"
					aria-label="Collapse sidebar"
					title="Collapse sidebar"
					onclick={() => appStore.toggleSidebar()}
				>
					<PanelLeftClose class="h-[18px] w-[18px]" />
				</button>
			{/if}
		</div>

		{#each primaryNav as item (item.href)}
			<a
				href={item.href}
				title={item.label}
				aria-label={item.label}
				class={[
					'nav-link',
					(item.href === '/'
						? page.url.pathname === '/'
						: page.url.pathname.startsWith(item.href)) && 'active'
				]}
			>
				<item.icon class="h-4 w-4 shrink-0" />
				{#if !appStore.sidebarCollapsed}
					<span>{item.label}</span>
				{/if}
			</a>
		{/each}

		{#if !appStore.sidebarCollapsed}
			<div class="mt-4 mb-1 px-3 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
				Administration
			</div>
		{:else}
			<div class="my-2 w-8 border-t border-[var(--border)]"></div>
		{/if}

		{#each adminNav as item (item.href)}
			<a
				href={item.href}
				title={item.label}
				aria-label={item.label}
				class={['nav-link', page.url.pathname === item.href && 'active']}
			>
				<item.icon class="h-4 w-4 shrink-0" />
				{#if !appStore.sidebarCollapsed}
					<span>{item.label}</span>
				{/if}
			</a>
		{/each}

		<div class={['mt-auto pt-3', appStore.sidebarCollapsed ? 'flex flex-col items-center gap-2' : 'w-full']}>
			<a
				href="/settings"
				title="Settings"
				aria-label="Settings"
				class={[
					'nav-link',
					(page.url.pathname === '/settings' || page.url.pathname === '/models') && 'active'
				]}
			>
				<Settings class="h-4 w-4 shrink-0" />
				{#if !appStore.sidebarCollapsed}
					<span>Settings</span>
				{/if}
			</a>

			<div class={['my-2 w-full border-t border-[var(--border)]']}></div>

			<div
				class={[
					'flex items-center',
					appStore.sidebarCollapsed ? 'flex-col gap-1.5' : 'w-full gap-1.5'
				]}
			>
				<div class={appStore.sidebarCollapsed ? '' : 'min-w-0 flex-1'}>
					<ContextSwitcher collapsed={appStore.sidebarCollapsed} />
				</div>
				<button
					type="button"
					class="sidebar-icon-btn"
					aria-label={appStore.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
					title={appStore.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
					onclick={() => appStore.toggleTheme()}
				>
					{#if appStore.theme === 'dark'}
						<Sun class="h-[18px] w-[18px] text-amber-300" />
					{:else}
						<Moon class="h-[18px] w-[18px]" />
					{/if}
				</button>
			</div>
		</div>
	</aside>

	<div class="main">
		<main class="content">
			{#if appStore.error}
				<div class="error-banner">{appStore.error}</div>
			{/if}
			{@render children()}
		</main>
	</div>
</div>

{#if !page.url.pathname.startsWith('/projects/')}
	<button
		type="button"
		class="group fixed right-6 bottom-6 z-40 inline-flex h-12 items-center rounded-full bg-[var(--accent-strong)] px-3.5 text-sm font-semibold text-white shadow-xl transition-all duration-300 ease-out hover:bg-[var(--accent)] hover:px-5 focus-visible:px-5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] cursor-pointer"
		aria-label="New Problem"
		onclick={() => (appStore.newProblemOpen = true)}
	>
		<PlusCircle class="h-5 w-5 shrink-0" />
		<span
			class="max-w-0 overflow-hidden whitespace-nowrap opacity-0 transition-all duration-300 ease-out group-hover:ml-2 group-hover:max-w-36 group-hover:opacity-100 group-focus-visible:ml-2 group-focus-visible:max-w-36 group-focus-visible:opacity-100"
		>
			New Problem
		</span>
	</button>
{/if}

<NewProjectDialog bind:open={appStore.newProjectOpen} />
<NewProblemDialog bind:open={appStore.newProblemOpen} />
<Toaster theme={appStore.theme} richColors position="top-right" />

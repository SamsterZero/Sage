<script lang="ts">
	import '../app.css';
	import {
		Cpu,
		FolderKanban,
		Layers,
		LayoutDashboard,
		Moon,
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
		{ href: '/clients', label: 'Clients', icon: Users },
		{ href: '/models', label: 'AI Providers', icon: Cpu },
		{ href: '/settings', label: 'Application Settings', icon: Settings }
	];

	onMount(() => {
		appStore.applyTheme();
		void appStore.refreshContext();
	});
</script>

<div class="shell">
	<aside class="sidebar">
		<div class="brand">
			<Sparkles class="h-5 w-5 text-teal-400" />
			<span><span class="text-teal-400">SAGE</span> Solver</span>
		</div>

		{#each primaryNav as item (item.href)}
			<a
				href={item.href}
				class={[
					'nav-link',
					(item.href === '/'
						? page.url.pathname === '/'
						: page.url.pathname.startsWith(item.href)) && 'active'
				]}
			>
				<item.icon class="h-4 w-4 shrink-0" />
				<span>{item.label}</span>
			</a>
		{/each}

		<div class="mt-4 mb-1 px-3 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
			Administration
		</div>

		{#each adminNav as item (item.href)}
			<a href={item.href} class={['nav-link', page.url.pathname === item.href && 'active']}>
				<item.icon class="h-4 w-4 shrink-0" />
				<span>{item.label}</span>
			</a>
		{/each}

		<div class="mt-auto pt-3">
			<div class="mb-2 flex items-center justify-end px-1">
				<button
					type="button"
					class="secondary"
					style="padding: 0.35rem 0.55rem;"
					aria-label={appStore.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
					title={appStore.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
					onclick={() => appStore.toggleTheme()}
				>
					{#if appStore.theme === 'dark'}
						<Sun class="h-4 w-4 text-amber-300" />
					{:else}
						<Moon class="h-4 w-4 text-slate-700" />
					{/if}
				</button>
			</div>
			<div class="mb-2 border-t border-slate-800"></div>
			<ContextSwitcher />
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

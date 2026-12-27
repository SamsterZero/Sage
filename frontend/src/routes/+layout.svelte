<script lang="ts">
	import '../app.css';
	import {
		Cpu,
		FolderKanban,
		Layers,
		LayoutDashboard,
		PlusCircle,
		Settings,
		Sparkles,
		Users,
		Workflow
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
		{ href: '/workspace', label: 'Problem Workspace', icon: Workflow },
		{ href: '/projects', label: 'Projects', icon: FolderKanban }
	];

	const adminNav = [
		{ href: '/workspaces', label: 'Workspaces', icon: Layers },
		{ href: '/clients', label: 'Clients', icon: Users },
		{ href: '/models', label: 'AI Providers', icon: Cpu },
		{ href: '/settings', label: 'Application Settings', icon: Settings }
	];

	onMount(() => {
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
			<a href={item.href} class={['nav-link', page.url.pathname === item.href && 'active']}>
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

<button
	type="button"
	class="fixed right-6 bottom-6 z-40 inline-flex items-center gap-2 rounded-full bg-teal-500 px-5 py-3 text-sm font-semibold text-slate-950 shadow-xl transition-all hover:scale-105 hover:bg-teal-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-300 cursor-pointer"
	aria-label="New Problem"
	onclick={() => (appStore.newProblemOpen = true)}
>
	<PlusCircle class="h-5 w-5" />
	<span>New Problem</span>
</button>

<NewProjectDialog bind:open={appStore.newProjectOpen} />
<NewProblemDialog bind:open={appStore.newProblemOpen} />
<Toaster theme="dark" richColors position="top-right" />

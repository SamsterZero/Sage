<script lang="ts">
	import '../app.css';
	import {
		Briefcase,
		Cpu,
		FolderKanban,
		Layers,
		LayoutDashboard,
		PlusCircle,
		RefreshCw,
		Settings,
		Sparkles,
		Users,
		Workflow
	} from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { Toaster } from 'svelte-sonner';
	import { page } from '$app/state';
	import NewProblemDialog from '$lib/components/NewProblemDialog.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { appStore } from '$lib/state.svelte';

	let { children } = $props();
	const isModelsPage = $derived(page.url.pathname === '/models');
	const isDashboardPage = $derived(page.url.pathname === '/');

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

	async function onWorkspaceChange(id: string) {
		appStore.selectWorkspace(id);
		await appStore.refreshContext();
	}
</script>

<div class="shell">
	<aside class="sidebar">
		<div class="brand">
			<Sparkles class="h-5 w-5 text-teal-400" />
			<span><span class="text-teal-400">SAGE</span> Solver</span>
		</div>

		<label class="mb-3 px-1 text-xs font-medium text-slate-400">
			<span class="row" style="gap: 0.4rem;">
				<Briefcase class="h-3.5 w-3.5 text-slate-400" />
				Workspace
			</span>
			<select
				value={appStore.activeWorkspace?.id ?? ''}
				onchange={(e) => onWorkspaceChange((e.currentTarget as HTMLSelectElement).value)}
			>
				{#each appStore.workspaces as ws (ws.id)}
					<option value={ws.id}>
						{ws.name}{ws.is_personal && ws.name.toLowerCase() !== 'personal' ? ' (Personal)' : ''}
					</option>
				{/each}
			</select>
		</label>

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
	</aside>

	<div class="main">
		<header class="topbar">
			<div class="context-bar">
				{#if !isModelsPage}
					<label style="flex-direction: row; align-items: center; gap: 0.45rem;">
						<FolderKanban class="h-4 w-4 text-slate-400" />
						<span>Problem</span>
						<select
							value={appStore.activeProject?.id ?? ''}
							onchange={(e) => appStore.selectProject((e.currentTarget as HTMLSelectElement).value)}
						>
							{#if appStore.projects.length === 0}
								<option value="">No problems yet</option>
							{:else}
								{#each appStore.projects as p (p.id)}
									<option value={p.id}>{p.name}</option>
								{/each}
							{/if}
						</select>
					</label>
				{/if}
			</div>
			{#if !isModelsPage && !isDashboardPage}
				<div class="row">
					<Button size="sm" onclick={() => (appStore.newProblemOpen = true)}>
						<PlusCircle class="h-3.5 w-3.5" />
						New Problem
					</Button>
					<Button variant="secondary" size="sm" onclick={() => appStore.refreshContext()}>
						<RefreshCw class="h-3.5 w-3.5" />
						Refresh
					</Button>
				</div>
			{/if}
		</header>

		<main class="content">
			{#if appStore.error}
				<div class="error-banner">{appStore.error}</div>
			{/if}
			{@render children()}
		</main>
	</div>
</div>

<NewProblemDialog bind:open={appStore.newProblemOpen} />
<Toaster theme="dark" richColors position="bottom-right" />

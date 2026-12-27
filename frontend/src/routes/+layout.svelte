<script lang="ts">
	import '../app.css';
	import {
		Bot,
		Briefcase,
		Cpu,
		FileText,
		FolderKanban,
		GitBranch,
		Layers,
		LayoutDashboard,
		ListChecks,
		RefreshCw,
		Settings,
		Sparkles,
		Users
	} from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { Toaster } from 'svelte-sonner';
	import { page } from '$app/state';
	import Button from '$lib/components/ui/Button.svelte';
	import { appStore } from '$lib/state.svelte';

	let { children } = $props();

	const navItems = [
		{ href: '/', label: 'Dashboard', icon: LayoutDashboard },
		{ href: '/workspaces', label: 'Workspaces', icon: Layers },
		{ href: '/clients', label: 'Clients', icon: Users },
		{ href: '/projects', label: 'Projects', icon: FolderKanban },
		{ href: '/sources', label: 'Sources', icon: FileText },
		{ href: '/analysis', label: 'Analysis', icon: Bot },
		{ href: '/solution-design', label: 'Solution Design', icon: GitBranch },
		{ href: '/implementation-plan', label: 'Implementation Plan', icon: ListChecks },
		{ href: '/models', label: 'Model Settings', icon: Cpu },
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
			<span><span class="text-teal-400">SAGE</span> Workspace</span>
		</div>
		{#each navItems as item (item.href)}
			<a href={item.href} class={['nav-link', page.url.pathname === item.href && 'active']}>
				<item.icon class="h-4 w-4 shrink-0" />
				<span>{item.label}</span>
			</a>
		{/each}
	</aside>

	<div class="main">
		<header class="topbar">
			<div class="context-bar">
				<label style="flex-direction: row; align-items: center; gap: 0.45rem;">
					<Briefcase class="h-4 w-4 text-slate-400" />
					<span>Workspace</span>
					<select
						value={appStore.activeWorkspace?.id ?? ''}
						onchange={(e) => onWorkspaceChange((e.currentTarget as HTMLSelectElement).value)}
					>
						{#each appStore.workspaces as ws (ws.id)}
							<option value={ws.id}>{ws.name}{ws.is_personal ? ' (Personal)' : ''}</option>
						{/each}
					</select>
				</label>

				<label style="flex-direction: row; align-items: center; gap: 0.45rem;">
					<FolderKanban class="h-4 w-4 text-slate-400" />
					<span>Project</span>
					<select
						value={appStore.activeProject?.id ?? ''}
						onchange={(e) => appStore.selectProject((e.currentTarget as HTMLSelectElement).value)}
					>
						{#if appStore.projects.length === 0}
							<option value="">No projects</option>
						{:else}
							{#each appStore.projects as p (p.id)}
								<option value={p.id}>{p.name}</option>
							{/each}
						{/if}
					</select>
				</label>
			</div>
			<Button variant="secondary" size="sm" onclick={() => appStore.refreshContext()}>
				<RefreshCw class="h-3.5 w-3.5" />
				Refresh
			</Button>
		</header>

		<main class="content">
			{#if appStore.error}
				<div class="error-banner">{appStore.error}</div>
			{/if}
			{@render children()}
		</main>
	</div>
</div>

<Toaster theme="dark" richColors position="bottom-right" />

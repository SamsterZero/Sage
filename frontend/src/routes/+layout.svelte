<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { appStore } from '$lib/state.svelte';

	let { children } = $props();

	const navItems = [
		{ href: '/', label: 'Dashboard' },
		{ href: '/workspaces', label: 'Workspaces' },
		{ href: '/clients', label: 'Clients' },
		{ href: '/projects', label: 'Projects' },
		{ href: '/sources', label: 'Sources' },
		{ href: '/analysis', label: 'Analysis' },
		{ href: '/solution-design', label: 'Solution Design' },
		{ href: '/implementation-plan', label: 'Implementation Plan' },
		{ href: '/models', label: 'Model Settings' },
		{ href: '/settings', label: 'Application Settings' }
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
		<div class="brand"><span>SAGE</span> Workspace</div>
		{#each navItems as item (item.href)}
			<a
				href={item.href}
				class={['nav-link', page.url.pathname === item.href && 'active']}
			>
				{item.label}
			</a>
		{/each}
	</aside>

	<div class="main">
		<header class="topbar">
			<div class="context-bar">
				<label style="flex-direction: row; align-items: center; gap: 0.45rem;">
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
			<button class="secondary" onclick={() => appStore.refreshContext()}>Refresh</button>
		</header>

		<main class="content">
			{#if appStore.error}
				<div class="error-banner">{appStore.error}</div>
			{/if}
			{@render children()}
		</main>
	</div>
</div>

<script lang="ts">
	import { appStore } from '$lib/state.svelte';
	import type { Client, ProjectStatus } from '$lib/types';

	let clients = $state<Client[]>([]);
	let name = $state('');
	let description = $state('');
	let clientId = $state('');
	let error = $state<string | null>(null);
	let busy = $state(false);

	$effect(() => {
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId) {
			clients = [];
			return;
		}
		void appStore.client
			.listClients(wsId)
			.then((res) => (clients = res))
			.catch((err) => (error = err instanceof Error ? err.message : 'Failed to load clients'));
	});

	async function create(e: SubmitEvent) {
		e.preventDefault();
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId || !name.trim()) return;
		busy = true;
		error = null;
		try {
			const proj = await appStore.client.createProject(wsId, {
				name: name.trim(),
				description: description.trim() || undefined,
				client_id: clientId || null
			});
			name = '';
			description = '';
			appStore.selectProject(proj.id);
			await appStore.refreshContext();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create project';
		} finally {
			busy = false;
		}
	}

	async function setStatus(id: string, status: ProjectStatus) {
		try {
			await appStore.client.updateProject(id, { status });
			await appStore.refreshContext();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to update project';
		}
	}

	async function remove(id: string) {
		try {
			await appStore.client.deleteProject(id);
			await appStore.refreshContext();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to delete project';
		}
	}
</script>

<h1>Projects</h1>
{#if error}
	<div class="error-banner">{error}</div>
{/if}

<form class="card stack" onsubmit={create}>
	<h2>Create Project</h2>
	<div class="grid-2">
		<label>
			Project Name
			<input type="text" bind:value={name} required placeholder="Invoice Reconciliation" />
		</label>
		<label>
			Client (optional)
			<select bind:value={clientId}>
				<option value="">Personal / Unassigned</option>
				{#each clients as c (c.id)}
					<option value={c.id}>{c.name}</option>
				{/each}
			</select>
		</label>
	</div>
	<label>
		Description
		<textarea bind:value={description} placeholder="Scope and goals..."></textarea>
	</label>
	<div>
		<button type="submit" disabled={busy || !appStore.activeWorkspace}>Create Project</button>
	</div>
</form>

<div class="card">
	<h2>Workspace Projects</h2>
	{#if appStore.projects.length === 0}
		<p class="muted">No projects in this workspace yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Status</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each appStore.projects as p (p.id)}
					<tr>
						<td>
							<strong>{p.name}</strong>
							{#if p.description}
								<div class="muted">{p.description}</div>
							{/if}
						</td>
						<td>
							<select
								value={p.status}
								onchange={(e) =>
									setStatus(p.id, (e.currentTarget as HTMLSelectElement).value as ProjectStatus)}
							>
								<option value="active">active</option>
								<option value="completed">completed</option>
								<option value="archived">archived</option>
							</select>
						</td>
						<td class="row">
							<button type="button" class="secondary" onclick={() => appStore.selectProject(p.id)}>
								Select
							</button>
							<button type="button" class="danger" onclick={() => remove(p.id)}>Delete</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>

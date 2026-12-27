<script lang="ts">
	import { FolderKanban, Plus } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import Dialog from '$lib/components/ui/Dialog.svelte';
	import { projectCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Client, ProjectStatus } from '$lib/types';

	let clients = $state<Client[]>([]);
	let name = $state('');
	let description = $state('');
	let clientId = $state('');
	let openCreate = $state(false);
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
		if (!wsId) return;
		const parsed = projectCreateSchema.safeParse({
			name,
			description,
			client_id: clientId || null
		});
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid project input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			const proj = await appStore.client.createProject(wsId, {
				name: parsed.data.name,
				description: parsed.data.description || undefined,
				client_id: parsed.data.client_id ?? null
			});
			name = '';
			description = '';
			openCreate = false;
			appStore.selectProject(proj.id);
			await appStore.refreshContext();
			toast.success(`Project "${proj.name}" created`);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create project';
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function setStatus(id: string, status: ProjectStatus) {
		try {
			await appStore.client.updateProject(id, { status });
			await appStore.refreshContext();
			toast.success(`Project marked ${status}`);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to update project';
			toast.error(error);
		}
	}

	async function remove(id: string) {
		try {
			await appStore.client.deleteProject(id);
			await appStore.refreshContext();
			toast.success('Project deleted');
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to delete project';
			toast.error(error);
		}
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<FolderKanban class="h-6 w-6 text-teal-400" />
		Projects
	</h1>
	<Button size="sm" onclick={() => (openCreate = true)} disabled={!appStore.activeWorkspace}>
		<Plus class="h-4 w-4" />
		New Project
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<Dialog
	bind:open={openCreate}
	title="New Project"
	description="Create a problem-solving project in the active workspace."
>
	<form class="stack" onsubmit={create}>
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
		<label>
			Description
			<textarea bind:value={description} placeholder="Scope and goals..."></textarea>
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (openCreate = false)}>Cancel</Button>
			<button type="submit" disabled={busy || !appStore.activeWorkspace}>Create Project</button>
		</div>
	</form>
</Dialog>

<div class="card">
	<h2>Workspace Projects</h2>
	{#if appStore.projects.length === 0}
		<div class="stack" style="align-items: flex-start;">
			<p class="muted">No projects in this workspace yet.</p>
			<Button size="sm" onclick={() => (openCreate = true)} disabled={!appStore.activeWorkspace}>
				<Plus class="h-4 w-4" />
				Create First Project
			</Button>
		</div>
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

<script lang="ts">
	import { Layers, Plus, X } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import { workspaceCreateSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';

	let name = $state('');
	let slug = $state('');
	let showCreate = $state(false);
	let error = $state<string | null>(null);
	let busy = $state(false);

	async function create(e: SubmitEvent) {
		e.preventDefault();
		const parsed = workspaceCreateSchema.safeParse({ name, slug });
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid workspace input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			const ws = await appStore.client.createWorkspace({
				name: parsed.data.name,
				slug: parsed.data.slug || undefined
			});
			name = '';
			slug = '';
			showCreate = false;
			appStore.selectWorkspace(ws.id);
			await appStore.refreshContext();
			toast.success(`Workspace "${ws.name}" created`);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create workspace';
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function remove(id: string) {
		error = null;
		try {
			await appStore.client.deleteWorkspace(id);
			await appStore.refreshContext();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to delete workspace';
		}
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<Layers class="h-6 w-6 text-teal-400" />
		Workspaces
	</h1>
	<Button
		variant={showCreate ? 'secondary' : 'default'}
		size="sm"
		onclick={() => (showCreate = !showCreate)}
	>
		{#if showCreate}
			<X class="h-4 w-4" />
			Close
		{:else}
			<Plus class="h-4 w-4" />
			New Workspace
		{/if}
	</Button>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

{#if showCreate}
	<form class="card stack" onsubmit={create}>
		<h2>Create Workspace</h2>
		<div class="grid-2">
			<label>
				Name
				<input type="text" bind:value={name} required placeholder="Freelance Clients" />
			</label>
			<label>
				Slug (optional)
				<input type="text" bind:value={slug} placeholder="freelance-clients" />
			</label>
		</div>
		<div>
			<button type="submit" disabled={busy}>Create Workspace</button>
		</div>
	</form>
{/if}

<div class="card">
	<h2>All Workspaces</h2>
	<table>
		<thead>
			<tr>
				<th>Name</th>
				<th>Slug</th>
				<th>Type</th>
				<th></th>
			</tr>
		</thead>
		<tbody>
			{#each appStore.workspaces as ws (ws.id)}
				<tr>
					<td>{ws.name}</td>
					<td><code>{ws.slug}</code></td>
					<td>{ws.is_personal ? 'Personal' : 'Standard'}</td>
					<td class="row">
						<button type="button" class="secondary" onclick={() => appStore.selectWorkspace(ws.id)}>
							Select
						</button>
						{#if !ws.is_personal}
							<button type="button" class="danger" onclick={() => remove(ws.id)}>Delete</button>
						{/if}
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>

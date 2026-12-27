<script lang="ts">
	import { appStore } from '$lib/state.svelte';

	let name = $state('');
	let slug = $state('');
	let error = $state<string | null>(null);
	let busy = $state(false);

	async function create(e: SubmitEvent) {
		e.preventDefault();
		if (!name.trim()) return;
		busy = true;
		error = null;
		try {
			const ws = await appStore.client.createWorkspace({
				name: name.trim(),
				slug: slug.trim() || undefined
			});
			name = '';
			slug = '';
			appStore.selectWorkspace(ws.id);
			await appStore.refreshContext();
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create workspace';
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

<h1>Workspaces</h1>
{#if error}
	<div class="error-banner">{error}</div>
{/if}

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

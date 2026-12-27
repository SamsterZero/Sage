<script lang="ts">
	import { appStore } from '$lib/state.svelte';
	import type { Client } from '$lib/types';

	let clients = $state<Client[]>([]);
	let name = $state('');
	let notes = $state('');
	let error = $state<string | null>(null);
	let busy = $state(false);

	$effect(() => {
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId) {
			clients = [];
			return;
		}
		void load(wsId);
	});

	async function load(wsId: string) {
		error = null;
		try {
			clients = await appStore.client.listClients(wsId);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to load clients';
		}
	}

	async function create(e: SubmitEvent) {
		e.preventDefault();
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId || !name.trim()) return;
		busy = true;
		error = null;
		try {
			await appStore.client.createClient(wsId, {
				name: name.trim(),
				notes: notes.trim() || undefined
			});
			name = '';
			notes = '';
			await load(wsId);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create client';
		} finally {
			busy = false;
		}
	}

	async function remove(id: string) {
		const wsId = appStore.activeWorkspace?.id;
		if (!wsId) return;
		try {
			await appStore.client.deleteClient(id);
			await load(wsId);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to delete client';
		}
	}
</script>

<h1>Clients</h1>
{#if error}
	<div class="error-banner">{error}</div>
{/if}

<form class="card stack" onsubmit={create}>
	<h2>Add Client ({appStore.activeWorkspace?.name ?? 'No Workspace'})</h2>
	<div class="grid-2">
		<label>
			Client Name
			<input type="text" bind:value={name} required placeholder="Northstar Corp" />
		</label>
		<label>
			Notes
			<input type="text" bind:value={notes} placeholder="Retail operations engagement" />
		</label>
	</div>
	<div>
		<button type="submit" disabled={busy || !appStore.activeWorkspace}>Create Client</button>
	</div>
</form>

<div class="card">
	<h2>Workspace Clients</h2>
	{#if clients.length === 0}
		<p class="muted">No clients in this workspace yet.</p>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Notes</th>
					<th></th>
				</tr>
			</thead>
			<tbody>
				{#each clients as c (c.id)}
					<tr>
						<td>{c.name}</td>
						<td class="muted">{c.notes ?? '—'}</td>
						<td><button type="button" class="danger" onclick={() => remove(c.id)}>Delete</button></td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>

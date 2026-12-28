<script lang="ts">
	import { FileText, Plus, Search, Upload } from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import Button from '$lib/components/ui/Button.svelte';
	import Sheet from '$lib/components/ui/Sheet.svelte';
	import { statusBadgeClass } from '$lib/diff';
	import { toUserErrorMessage } from '$lib/errors';
	import { manualSourceSchema } from '$lib/schemas';
	import { appStore } from '$lib/state.svelte';
	import type { Source, SourceChunk, SourceSearchHit, SourceType } from '$lib/types';

	let sources = $state<Source[]>([]);
	let manualName = $state('Problem Description');
	let manualContent = $state('');
	let uploadFile = $state<File | null>(null);
	let uploadType = $state<SourceType | ''>('');
	let searchQuery = $state('');
	let searchHits = $state<SourceSearchHit[]>([]);
	let selectedChunks = $state<SourceChunk[]>([]);
	let selectedSourceName = $state('');

	let openManualDrawer = $state(false);
	let openUploadDrawer = $state(false);
	let openChunksDrawer = $state(false);
	let error = $state<string | null>(null);
	let busy = $state(false);

	$effect(() => {
		const pid = appStore.activeProject?.id;
		if (!pid) {
			sources = [];
			searchHits = [];
			selectedChunks = [];
			return;
		}
		void loadSources(pid);
	});

	async function loadSources(projectId: string) {
		error = null;
		try {
			sources = await appStore.client.listSources(projectId);
		} catch (err) {
			error = toUserErrorMessage(err, 'Failed to load sources');
		}
	}

	async function submitManual(e: SubmitEvent) {
		e.preventDefault();
		const pid = appStore.activeProject?.id;
		if (!pid) return;
		const parsed = manualSourceSchema.safeParse({ name: manualName, content: manualContent });
		if (!parsed.success) {
			error = parsed.error.issues[0]?.message ?? 'Invalid source input';
			toast.error(error);
			return;
		}
		busy = true;
		error = null;
		try {
			await appStore.client.ingestManualSource(pid, parsed.data);
			manualContent = '';
			openManualDrawer = false;
			await loadSources(pid);
			toast.success('Problem description ingested');
		} catch (err) {
			error = toUserErrorMessage(err, 'Manual ingestion failed');
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function submitUpload(e: SubmitEvent) {
		e.preventDefault();
		const pid = appStore.activeProject?.id;
		if (!pid || !uploadFile) return;
		busy = true;
		error = null;
		try {
			await appStore.client.uploadSourceFile(
				pid,
				uploadFile,
				uploadType ? (uploadType as SourceType) : undefined
			);
			uploadFile = null;
			openUploadDrawer = false;
			await loadSources(pid);
			toast.success('Document ingested and indexed');
		} catch (err) {
			error = toUserErrorMessage(err, 'File upload failed');
			toast.error(error);
		} finally {
			busy = false;
		}
	}

	async function runSearch(e: SubmitEvent) {
		e.preventDefault();
		const pid = appStore.activeProject?.id;
		if (!pid || !searchQuery.trim()) return;
		error = null;
		try {
			searchHits = await appStore.client.searchSources(pid, searchQuery.trim());
		} catch (err) {
			error = toUserErrorMessage(err, 'Search failed');
			toast.error(error);
		}
	}

	async function inspectChunks(src: Source) {
		selectedSourceName = src.name;
		selectedChunks = await appStore.client.listSourceChunks(src.id);
		openChunksDrawer = true;
	}

	async function removeSource(id: string) {
		const pid = appStore.activeProject?.id;
		if (!pid) return;
		await appStore.client.deleteSource(id);
		await loadSources(pid);
		toast.success('Source deleted');
	}
</script>

<div class="row" style="justify-content: space-between;">
	<h1>
		<FileText class="h-6 w-6 text-teal-400" />
		Evidence & Sources
	</h1>
	<div class="row">
		<Button
			size="sm"
			onclick={() => (openManualDrawer = true)}
			disabled={!appStore.activeProject}
		>
			<Plus class="h-4 w-4" />
			Add Problem Description
		</Button>
		<Button
			variant="secondary"
			size="sm"
			onclick={() => (openUploadDrawer = true)}
			disabled={!appStore.activeProject}
		>
			<Upload class="h-4 w-4" />
			Upload Document / MOM
		</Button>
	</div>
</div>

{#if error}
	<div class="error-banner">{error}</div>
{/if}

<Sheet
	bind:open={openManualDrawer}
	title="Enter Problem Description"
	description="Add a manual problem statement or notes for the active project."
>
	<form class="stack" onsubmit={submitManual}>
		<label>
			Title
			<input type="text" bind:value={manualName} required />
		</label>
		<label>
			Description
			<textarea
				bind:value={manualContent}
				required
				style="min-height: 220px;"
				placeholder="Describe the business problem..."
			></textarea>
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (openManualDrawer = false)}>Cancel</Button>
			<button type="submit" disabled={busy || !appStore.activeProject}>Save Description</button>
		</div>
	</form>
</Sheet>

<Sheet
	bind:open={openUploadDrawer}
	title="Upload Document or MOM Transcript"
	description="Supported: MOM JSON, MOM Markdown, Markdown, PDF, DOCX, and TXT."
>
	<form class="stack" onsubmit={submitUpload}>
		<label>
			File (.json, .md, .pdf, .docx, .txt)
			<input
				type="file"
				onchange={(e) => {
					const files = (e.currentTarget as HTMLInputElement).files;
					uploadFile = files?.[0] ?? null;
				}}
			/>
		</label>
		<label>
			Source Type (optional override)
			<select bind:value={uploadType}>
				<option value="">Auto-detect from extension</option>
				<option value="mom_json">MOM JSON Transcript</option>
				<option value="mom_markdown">MOM Markdown Transcript</option>
				<option value="markdown">Markdown Document</option>
				<option value="pdf">PDF Document</option>
				<option value="docx">DOCX Document</option>
			</select>
		</label>
		<div class="row" style="justify-content: flex-end;">
			<Button variant="secondary" onclick={() => (openUploadDrawer = false)}>Cancel</Button>
			<button type="submit" disabled={busy || !uploadFile || !appStore.activeProject}>
				Upload & Ingest
			</button>
		</div>
	</form>
</Sheet>

<Sheet
	bind:open={openChunksDrawer}
	title={`Chunks: ${selectedSourceName}`}
	description="Extracted segments and provenance metadata."
>
	<div class="stack">
		{#each selectedChunks as c (c.id)}
			<div class="card" style="background: var(--bg);">
				<div class="muted">
					#{c.chunk_index} · {JSON.stringify(c.location)} · ~{c.token_estimate} tokens
				</div>
				<p style="margin: 0.35rem 0 0; white-space: pre-wrap;">{c.content}</p>
			</div>
		{/each}
	</div>
</Sheet>

<form class="card stack" onsubmit={runSearch}>
	<h2 class="row">
		<Search class="h-4 w-4 text-teal-400" />
		Search Evidence (FTS5)
	</h2>
	<div class="row">
		<input
			style="flex: 1; min-width: 240px;"
			type="text"
			bind:value={searchQuery}
			placeholder="Search ingested chunks..."
		/>
		<button type="submit" disabled={!appStore.activeProject}>Search</button>
	</div>
	{#if searchHits.length > 0}
		<div class="stack">
			{#each searchHits as hit (hit.chunk.id)}
				<div class="card" style="background: var(--bg);">
					<div class="row">
						<span class="badge">{hit.source_name}</span>
						<span class="muted">chunk #{hit.chunk.chunk_index}</span>
						<span class="muted">{JSON.stringify(hit.chunk.location)}</span>
					</div>
					<p style="margin: 0.4rem 0 0;">{hit.chunk.content}</p>
				</div>
			{/each}
		</div>
	{/if}
</form>

<section class="stack">
	<h2>Project Sources ({sources.length})</h2>
	{#if sources.length === 0}
		<div class="row">
			<p class="muted" style="margin: 0;">No sources ingested yet.</p>
			<Button size="sm" onclick={() => (openManualDrawer = true)} disabled={!appStore.activeProject}>
				<Plus class="h-4 w-4" />
				Add Problem Description
			</Button>
		</div>
	{:else}
		<table>
			<thead>
				<tr>
					<th>Name</th>
					<th>Type</th>
					<th>Status</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each sources as s (s.id)}
					<tr>
						<td>{s.name}</td>
						<td><code>{s.source_type}</code></td>
						<td><span class="badge {statusBadgeClass(s.processing_status)}">{s.processing_status}</span></td>
						<td class="row">
							<button type="button" class="secondary" onclick={() => inspectChunks(s)}>Chunks</button>
							<button type="button" class="danger" onclick={() => removeSource(s.id)}>Delete</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</section>

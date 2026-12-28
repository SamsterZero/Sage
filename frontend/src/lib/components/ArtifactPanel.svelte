<script lang="ts">
	import {
		BookOpen,
		CheckCircle2,
		Code,
		Copy,
		Download,
		FileDiff,
		Pencil,
		RotateCcw,
		Save,
		XCircle
	} from '@lucide/svelte';
	import { toast } from 'svelte-sonner';
	import ArtifactContentView from '$lib/components/ArtifactContentView.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import { computeJsonDiff, statusBadgeClass } from '$lib/diff';
	import { toUserErrorMessage } from '$lib/errors';
	import { appStore } from '$lib/state.svelte';
	import type { AgentArtifact, Approval, ApprovalStatus, SourceReference } from '$lib/types';

	interface Props {
		title: string;
		artifacts: AgentArtifact[];
		approvals: Approval[];
		onRevise: (artifactId: string, content: Record<string, unknown>) => Promise<void>;
		onDecide: (
			approvalId: string,
			decision: ApprovalStatus,
			notes: string,
			answers: Record<string, string>
		) => Promise<void>;
	}

	let { title, artifacts, approvals, onRevise, onDecide }: Props = $props();

	let selectedId = $state('');
	let compareId = $state('');
	let editMode = $state(false);
	let showRawJson = $state(false);
	let editJson = $state('');
	let reviewerNotes = $state('');
	let answers = $state<Record<string, string>>({});
	let localError = $state<string | null>(null);
	let busy = $state(false);

	const activeArtifact = $derived(
		artifacts.find((a) => a.id === selectedId) ?? artifacts[artifacts.length - 1]
	);

	const compareArtifact = $derived(artifacts.find((a) => a.id === compareId));

	const pendingApproval = $derived(
		activeArtifact
			? approvals.find((ap) => ap.artifact_id === activeArtifact.id && ap.status === 'pending')
			: undefined
	);

	const sourceRefs = $derived(
		(activeArtifact?.content?.source_references as SourceReference[] | undefined) ?? []
	);

	const openQuestions = $derived(
		(activeArtifact?.content?.open_questions as string[] | undefined) ?? []
	);

	const diffs = $derived(
		activeArtifact && compareArtifact
			? computeJsonDiff(compareArtifact.content, activeArtifact.content)
			: []
	);

	function badgeVariant(status: string): 'default' | 'ok' | 'warn' | 'danger' {
		const cls = statusBadgeClass(status);
		return cls === 'ok' || cls === 'warn' || cls === 'danger' ? cls : 'default';
	}

	function startEdit() {
		if (!activeArtifact) return;
		editJson = JSON.stringify(activeArtifact.content, null, 2);
		editMode = true;
		localError = null;
	}

	async function saveRevision() {
		if (!activeArtifact) return;
		localError = null;
		let parsed: Record<string, unknown>;
		try {
			parsed = JSON.parse(editJson) as Record<string, unknown>;
		} catch {
			localError = 'The JSON content is invalid. Check the syntax and try again.';
			return;
		}
		busy = true;
		try {
			await onRevise(activeArtifact.id, parsed);
			editMode = false;
			selectedId = '';
			toast.success('Saved new artifact revision');
		} catch (err) {
			localError = toUserErrorMessage(err, 'Failed to save revision');
			toast.error(localError);
		} finally {
			busy = false;
		}
	}

	async function submitDecision(decision: ApprovalStatus) {
		if (!pendingApproval) return;
		localError = null;
		busy = true;
		try {
			await onDecide(pendingApproval.id, decision, reviewerNotes, answers);
			reviewerNotes = '';
			toast.success(`Decision recorded: ${decision}`);
		} catch (err) {
			localError = toUserErrorMessage(err, 'Failed to submit approval');
			toast.error(localError);
		} finally {
			busy = false;
		}
	}

	async function downloadMarkdown() {
		if (!activeArtifact) return;
		try {
			const md = await appStore.client.exportArtifactMarkdown(activeArtifact.id);
			const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${activeArtifact.artifact_type}-v${activeArtifact.version}.md`;
			a.click();
			URL.revokeObjectURL(url);
			toast.success('Markdown report downloaded');
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to export Markdown'));
		}
	}

	async function copyMarkdown() {
		if (!activeArtifact) return;
		try {
			const md = await appStore.client.exportArtifactMarkdown(activeArtifact.id);
			await navigator.clipboard.writeText(md);
			toast.success('Markdown copied to clipboard');
		} catch (err) {
			toast.error(toUserErrorMessage(err, 'Failed to copy Markdown'));
		}
	}
</script>

<Card class="stack">
	<div class="row" style="justify-content: space-between;">
		<h2>{title}</h2>
		{#if activeArtifact}
			<div class="row">
				<Badge variant={badgeVariant(activeArtifact.status)}>{activeArtifact.status}</Badge>
				<Badge>v{activeArtifact.version} ({activeArtifact.created_by})</Badge>
			</div>
		{/if}
	</div>

	{#if localError}
		<div class="error-banner">{localError}</div>
	{/if}

	{#if artifacts.length === 0}
		<p class="muted">No artifact generated for this stage yet.</p>
	{:else if activeArtifact}
		<div class="row">
			<label style="min-width: 180px;">
				Version
				<select bind:value={selectedId}>
					{#each artifacts as art (art.id)}
						<option value={art.id}>v{art.version} ({art.created_by}) — {art.status}</option>
					{/each}
				</select>
			</label>

			{#if artifacts.length > 1}
				<label style="min-width: 180px;">
					Compare against
					<select bind:value={compareId}>
						<option value="">(none)</option>
						{#each artifacts.filter((a) => a.id !== activeArtifact.id) as other (other.id)}
							<option value={other.id}>v{other.version} ({other.created_by})</option>
						{/each}
					</select>
				</label>
			{/if}

			{#if !editMode}
				<Button
					variant="secondary"
					size="sm"
					onclick={() => (showRawJson = !showRawJson)}
				>
					<Code class="h-3.5 w-3.5" />
					{showRawJson ? 'Formatted View' : 'Raw JSON'}
				</Button>
				<Button variant="secondary" size="sm" onclick={copyMarkdown}>
					<Copy class="h-3.5 w-3.5" />
					Copy .md
				</Button>
				<Button variant="secondary" size="sm" onclick={downloadMarkdown}>
					<Download class="h-3.5 w-3.5" />
					Export .md
				</Button>
			{/if}

			{#if activeArtifact.status !== 'superseded' && !editMode}
				<Button variant="secondary" size="sm" onclick={startEdit}>
					<Pencil class="h-3.5 w-3.5" />
					Edit & Save Revision
				</Button>
			{/if}
		</div>

		{#if compareArtifact}
			<div class="card" style="background: var(--bg);">
				<h3 class="row">
					<FileDiff class="h-4 w-4 text-sky-400" />
					Diff: v{compareArtifact.version} → v{activeArtifact.version}
				</h3>
				{#if diffs.length === 0}
					<p class="muted">No field differences.</p>
				{:else}
					<div class="stack">
						{#each diffs as d (d.key)}
							<div>
								<strong>{d.key}</strong> <Badge>{d.kind}</Badge>
								<div class="grid-2" style="margin-top: 0.3rem;">
									<pre class="code">{d.before || '(absent)'}</pre>
									<pre class="code">{d.after || '(removed)'}</pre>
								</div>
							</div>
						{/each}
					</div>
				{/if}
			</div>
		{/if}

		{#if editMode}
			<div class="stack">
				<textarea bind:value={editJson} style="min-height: 260px; font-family: monospace;"></textarea>
				<div class="row">
					<Button onclick={saveRevision} disabled={busy}>
						<Save class="h-4 w-4" />
						Save New Revision
					</Button>
					<Button variant="secondary" onclick={() => (editMode = false)} disabled={busy}>
						Cancel
					</Button>
				</div>
			</div>
		{:else if showRawJson}
			<pre class="code">{JSON.stringify(activeArtifact.content, null, 2)}</pre>
		{:else}
			<ArtifactContentView
				artifactType={activeArtifact.artifact_type}
				content={activeArtifact.content}
			/>
		{/if}

		{#if sourceRefs.length > 0}
			<div>
				<h3 class="row">
					<BookOpen class="h-4 w-4 text-sky-400" />
					Source References ({sourceRefs.length})
				</h3>
				<div class="stack">
					{#each sourceRefs as ref (ref.chunk_id + '-' + ref.source_id)}
						<div class="card" style="background: var(--bg); padding: 0.65rem;">
							<div class="row">
								<Badge>{ref.source_name}</Badge>
								<span class="muted">chunk #{ref.chunk_id}</span>
								{#if ref.location}
									<span class="muted">{ref.location}</span>
								{/if}
							</div>
							{#if ref.excerpt}
								<p style="margin: 0.35rem 0 0; font-size: 0.86rem;">{ref.excerpt}</p>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}

		{#if pendingApproval}
			<section class="stack" style="padding-top: 0.75rem; border-top: 1px solid var(--border);">
				<h3>Human Approval Gate</h3>
				<div class="stack">
					{#if openQuestions.length > 0}
						{#each openQuestions as q (q)}
							<label>
								{q}
								<input
									type="text"
									placeholder="Answer clarification question..."
									value={answers[q] ?? ''}
									oninput={(e) =>
										(answers = { ...answers, [q]: (e.currentTarget as HTMLInputElement).value })}
								/>
							</label>
						{/each}
					{/if}

					<label>
						Reviewer Notes
						<textarea
							bind:value={reviewerNotes}
							placeholder="Notes, rationale, or revision instructions..."
						></textarea>
					</label>

					<div class="row">
						<Button variant="success" onclick={() => submitDecision('approved')} disabled={busy}>
							<CheckCircle2 class="h-4 w-4" />
							Approve & Continue
						</Button>
						<Button
							variant="secondary"
							onclick={() => submitDecision('revision_requested')}
							disabled={busy}
						>
							<RotateCcw class="h-4 w-4" />
							Request Revision
						</Button>
						<Button variant="destructive" onclick={() => submitDecision('rejected')} disabled={busy}>
							<XCircle class="h-4 w-4" />
							Reject
						</Button>
					</div>
				</div>
			</section>
		{/if}
	{/if}
</Card>

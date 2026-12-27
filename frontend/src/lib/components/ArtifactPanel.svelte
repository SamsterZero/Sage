<script lang="ts">
	import { computeJsonDiff, statusBadgeClass } from '$lib/diff';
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
		} catch (err) {
			localError = err instanceof Error ? err.message : 'Invalid JSON';
			return;
		}
		busy = true;
		try {
			await onRevise(activeArtifact.id, parsed);
			editMode = false;
			selectedId = '';
		} catch (err) {
			localError = err instanceof Error ? err.message : 'Failed to save revision';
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
		} catch (err) {
			localError = err instanceof Error ? err.message : 'Failed to submit approval';
		} finally {
			busy = false;
		}
	}
</script>

<div class="card stack">
	<div class="row" style="justify-content: space-between;">
		<h2>{title}</h2>
		{#if activeArtifact}
			<div class="row">
				<span class="badge {statusBadgeClass(activeArtifact.status)}">{activeArtifact.status}</span>
				<span class="badge">v{activeArtifact.version} ({activeArtifact.created_by})</span>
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

			{#if activeArtifact.status !== 'superseded' && !editMode}
				<button class="secondary" onclick={startEdit}>Edit & Save Revision</button>
			{/if}
		</div>

		{#if compareArtifact}
			<div class="card" style="background: var(--bg);">
				<h3>Diff: v{compareArtifact.version} → v{activeArtifact.version}</h3>
				{#if diffs.length === 0}
					<p class="muted">No field differences.</p>
				{:else}
					<div class="stack">
						{#each diffs as d (d.key)}
							<div>
								<strong>{d.key}</strong> <span class="badge">{d.kind}</span>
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
					<button onclick={saveRevision} disabled={busy}>Save New Revision</button>
					<button class="secondary" onclick={() => (editMode = false)} disabled={busy}>
						Cancel
					</button>
				</div>
			</div>
		{:else}
			<pre class="code">{JSON.stringify(activeArtifact.content, null, 2)}</pre>
		{/if}

		{#if sourceRefs.length > 0}
			<div>
				<h3>Source References ({sourceRefs.length})</h3>
				<div class="stack">
					{#each sourceRefs as ref (ref.chunk_id + '-' + ref.source_id)}
						<div class="card" style="background: var(--bg); padding: 0.65rem;">
							<div class="row">
								<span class="badge">{ref.source_name}</span>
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
			<div class="card" style="background: var(--surface-alt);">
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
						<button class="ok" onclick={() => submitDecision('approved')} disabled={busy}>
							Approve & Continue
						</button>
						<button
							class="secondary"
							onclick={() => submitDecision('revision_requested')}
							disabled={busy}
						>
							Request Revision
						</button>
						<button class="danger" onclick={() => submitDecision('rejected')} disabled={busy}>
							Reject
						</button>
					</div>
				</div>
			</div>
		{/if}
	{/if}
</div>

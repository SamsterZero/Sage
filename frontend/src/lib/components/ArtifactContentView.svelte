<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import type { ArtifactType } from '$lib/types';

	let {
		artifactType,
		content
	}: {
		artifactType: ArtifactType;
		content: Record<string, unknown>;
	} = $props();

	function asText(val: unknown): string {
		return typeof val === 'string' ? val.trim() : '';
	}

	function asStringList(val: unknown): string[] {
		if (!Array.isArray(val)) return [];
		return val.map((item) => (typeof item === 'string' ? item.trim() : '')).filter(Boolean);
	}

	function asRecord(val: unknown): Record<string, unknown> | null {
		return val && typeof val === 'object' && !Array.isArray(val)
			? (val as Record<string, unknown>)
			: null;
	}

	function asRecordList(val: unknown): Record<string, unknown>[] {
		if (!Array.isArray(val)) return [];
		return val.filter(
			(item): item is Record<string, unknown> =>
				Boolean(item) && typeof item === 'object' && !Array.isArray(item)
		);
	}

	const execSummary = $derived(asText(content.executive_summary));
	const currentSituation = $derived(asText(content.current_situation));
	const objectives = $derived(asStringList(content.business_objectives));
	const problems = $derived(asStringList(content.identified_problems));
	const stakeholders = $derived(asRecordList(content.stakeholders));
	const funcReqs = $derived(asRecordList(content.functional_requirements));
	const nonFuncReqs = $derived(asRecordList(content.non_functional_requirements));
	const constraints = $derived(asStringList(content.constraints));
	const assumptions = $derived(asStringList(content.assumptions));
	const openQuestions = $derived(asStringList(content.open_questions));
	const contradictions = $derived(asStringList(content.contradictions_or_gaps));

	const recommended = $derived(asRecord(content.recommended_approach));
	const alternatives = $derived(asRecordList(content.alternative_approaches));
	const justification = $derived(asText(content.justification));
	const architecture = $derived(asText(content.architecture));
	const estimatedComplexity = $derived(asText(content.estimated_complexity));
	const comparisonCriteria = $derived(asStringList(content.comparison_criteria));
	const tradeOffs = $derived(asStringList(content.trade_offs));
	const techRecs = $derived(asStringList(content.technology_recommendations));

	const planObjectives = $derived(asStringList(content.objectives));
	const prerequisites = $derived(asStringList(content.prerequisites));
	const phases = $derived(asRecordList(content.phases));
	const tasks = $derived(asRecordList(content.tasks));
	const dependencies = $derived(asStringList(content.dependencies));
	const deliverables = $derived(asStringList(content.deliverables));
	const acceptanceCriteria = $derived(asStringList(content.acceptance_criteria));
	const estimatesText = $derived(asText(content.estimates_and_confidence));

	const risks = $derived(asRecordList(content.risks));
</script>

<div class="card stack" style="background: var(--bg); gap: 0;">
	{#if artifactType === 'problem_brief'}
		{#if execSummary || currentSituation}
			<div class="section-block stack" style="gap: 1.25rem;">
				{#if execSummary}
					<div>
						<h4 class="section-heading">Executive Summary</h4>
						<p class="prose-block">{execSummary}</p>
					</div>
				{/if}
				{#if currentSituation}
					<div>
						<h4 class="section-heading">Current Situation</h4>
						<p class="prose-block">{currentSituation}</p>
					</div>
				{/if}
			</div>
		{/if}

		{#if problems.length > 0 || objectives.length > 0}
			<div class="section-block grid-2">
				{#if problems.length > 0}
					<div>
						<h4 class="section-heading">Identified Problems</h4>
						<ul class="clean-list">
							{#each problems as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
				{#if objectives.length > 0}
					<div>
						<h4 class="section-heading">Business Objectives</h4>
						<ul class="clean-list">
							{#each objectives as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
			</div>
		{/if}

		{#if stakeholders.length > 0}
			<div class="section-block">
				<h4 class="section-heading">Stakeholders</h4>
				<div class="stack" style="gap: 0;">
					{#each stakeholders as st, i (asText(st.name_or_role) || String(i))}
						{@const interests = asStringList(st.interests)}
						<div class="divided-item">
							<div class="row" style="justify-content: space-between;">
								<strong>{asText(st.name_or_role) || 'Stakeholder'}</strong>
								{#if asText(st.influence)}
									<Badge>Influence: {asText(st.influence)}</Badge>
								{/if}
							</div>
							{#if interests.length > 0}
								<ul class="clean-list" style="margin-top: 0.4rem;">
									{#each interests as interest (interest)}
										<li>{interest}</li>
									{/each}
								</ul>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}

		{#if funcReqs.length > 0 || nonFuncReqs.length > 0}
			<div class="section-block stack" style="gap: 1.25rem;">
				{#if funcReqs.length > 0}
					<div>
						<h4 class="section-heading">Functional Requirements</h4>
						<div class="stack" style="gap: 0;">
							{#each funcReqs as req, i (asText(req.id) || String(i))}
								<div
									class="divided-item row"
									style="justify-content: space-between; align-items: flex-start;"
								>
									<div style="flex: 1;">
										{#if asText(req.id)}
											<Badge>{asText(req.id)}</Badge>
										{/if}
										<span style="margin-left: 0.35rem;">{asText(req.description)}</span>
									</div>
									{#if asText(req.priority)}
										<Badge>{asText(req.priority)}</Badge>
									{/if}
								</div>
							{/each}
						</div>
					</div>
				{/if}

				{#if nonFuncReqs.length > 0}
					<div>
						<h4 class="section-heading">Non-Functional Requirements</h4>
						<div class="stack" style="gap: 0;">
							{#each nonFuncReqs as req, i (asText(req.id) || String(i))}
								<div
									class="divided-item row"
									style="justify-content: space-between; align-items: flex-start;"
								>
									<div style="flex: 1;">
										{#if asText(req.id)}
											<Badge>{asText(req.id)}</Badge>
										{/if}
										<span style="margin-left: 0.35rem;">{asText(req.description)}</span>
									</div>
									{#if asText(req.priority)}
										<Badge>{asText(req.priority)}</Badge>
									{/if}
								</div>
							{/each}
						</div>
					</div>
				{/if}
			</div>
		{/if}

		{#if constraints.length > 0 || assumptions.length > 0}
			<div class="section-block grid-2">
				{#if constraints.length > 0}
					<div>
						<h4 class="section-heading">Constraints</h4>
						<ul class="clean-list">
							{#each constraints as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
				{#if assumptions.length > 0}
					<div>
						<h4 class="section-heading">Assumptions</h4>
						<ul class="clean-list">
							{#each assumptions as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
			</div>
		{/if}

		{#if openQuestions.length > 0 || contradictions.length > 0}
			<div class="section-block grid-2">
				{#if openQuestions.length > 0}
					<div>
						<h4 class="section-heading">Open Questions</h4>
						<ul class="clean-list">
							{#each openQuestions as q (q)}
								<li>{q}</li>
							{/each}
						</ul>
					</div>
				{/if}
				{#if contradictions.length > 0}
					<div>
						<h4 class="section-heading">Contradictions & Gaps</h4>
						<ul class="clean-list">
							{#each contradictions as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
			</div>
		{/if}
	{:else if artifactType === 'solution_design'}
		{#if recommended}
			<div class="section-block">
				<div class="row" style="justify-content: space-between; margin-bottom: 0.4rem;">
					<h4 class="section-heading" style="margin: 0;">Recommended Approach</h4>
					<div class="row" style="gap: 0.35rem;">
						{#if asText(recommended.category)}
							<Badge>{asText(recommended.category)}</Badge>
						{/if}
						{#if estimatedComplexity}
							<Badge>Complexity: {estimatedComplexity}</Badge>
						{/if}
					</div>
				</div>
				{#if asText(recommended.name)}
					<p style="margin: 0 0 0.35rem; font-weight: 600; font-size: 1rem;">
						{asText(recommended.name)}
					</p>
				{/if}
				{#if asText(recommended.summary)}
					<p class="prose-block">{asText(recommended.summary)}</p>
				{/if}
				<div class="row" style="margin-top: 0.5rem; gap: 0.35rem;">
					{#if asText(recommended.estimated_cost_tier)}
						<Badge>Cost: {asText(recommended.estimated_cost_tier)}</Badge>
					{/if}
					{#if asText(recommended.complexity)}
						<Badge>Complexity: {asText(recommended.complexity)}</Badge>
					{/if}
					{#if asText(recommended.maintainability)}
						<Badge>Maintainability: {asText(recommended.maintainability)}</Badge>
					{/if}
				</div>
				{#if asStringList(recommended.pros).length > 0 || asStringList(recommended.cons).length > 0}
					<div class="grid-2" style="margin-top: 0.75rem;">
						{#if asStringList(recommended.pros).length > 0}
							<div>
								<strong class="text-xs uppercase opacity-75">Pros</strong>
								<ul class="clean-list">
									{#each asStringList(recommended.pros) as pro (pro)}
										<li>{pro}</li>
									{/each}
								</ul>
							</div>
						{/if}
						{#if asStringList(recommended.cons).length > 0}
							<div>
								<strong class="text-xs uppercase opacity-75">Cons</strong>
								<ul class="clean-list">
									{#each asStringList(recommended.cons) as con (con)}
										<li>{con}</li>
									{/each}
								</ul>
							</div>
						{/if}
					</div>
				{/if}
			</div>
		{/if}

		{#if justification || architecture}
			<div class="section-block stack" style="gap: 1.25rem;">
				{#if justification}
					<div>
						<h4 class="section-heading">Justification</h4>
						<p class="prose-block">{justification}</p>
					</div>
				{/if}
				{#if architecture}
					<div>
						<h4 class="section-heading">Architecture</h4>
						<p class="prose-block">{architecture}</p>
					</div>
				{/if}
			</div>
		{/if}

		{#if techRecs.length > 0 || comparisonCriteria.length > 0 || tradeOffs.length > 0}
			<div class="section-block stack" style="gap: 1.25rem;">
				{#if techRecs.length > 0 || tradeOffs.length > 0}
					<div class="grid-2">
						{#if techRecs.length > 0}
							<div>
								<h4 class="section-heading">Technology Recommendations</h4>
								<ul class="clean-list">
									{#each techRecs as item (item)}
										<li>{item}</li>
									{/each}
								</ul>
							</div>
						{/if}
						{#if tradeOffs.length > 0}
							<div>
								<h4 class="section-heading">Trade-Offs</h4>
								<ul class="clean-list">
									{#each tradeOffs as item (item)}
										<li>{item}</li>
									{/each}
								</ul>
							</div>
						{/if}
					</div>
				{/if}
				{#if comparisonCriteria.length > 0}
					<div>
						<h4 class="section-heading">Comparison Criteria</h4>
						<ul class="clean-list">
							{#each comparisonCriteria as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
			</div>
		{/if}

		{#if alternatives.length > 0}
			{#if recommended}
				<div class="section-block">
					<h4 class="section-heading">Solution Comparison</h4>
					<table>
						<thead>
							<tr>
								<th>Option</th>
								<th>Category</th>
								<th>Cost Tier</th>
								<th>Complexity</th>
								<th>Maintainability</th>
							</tr>
						</thead>
						<tbody>
							<tr>
								<td>
									<strong>{asText(recommended.name) || 'Recommended'}</strong>
									<Badge>Recommended</Badge>
								</td>
								<td>{asText(recommended.category) || '—'}</td>
								<td>{asText(recommended.estimated_cost_tier) || '—'}</td>
								<td>{asText(recommended.complexity) || '—'}</td>
								<td>{asText(recommended.maintainability) || '—'}</td>
							</tr>
							{#each alternatives as alt, i (asText(alt.id) || asText(alt.name) || String(i))}
								<tr>
									<td>{asText(alt.name) || `Option ${i + 1}`}</td>
									<td>{asText(alt.category) || '—'}</td>
									<td>{asText(alt.estimated_cost_tier) || '—'}</td>
									<td>{asText(alt.complexity) || '—'}</td>
									<td>{asText(alt.maintainability) || '—'}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}

			<div class="section-block">
				<h4 class="section-heading">Alternative Approaches</h4>
				<div class="stack" style="gap: 0;">
					{#each alternatives as alt, i (asText(alt.id) || asText(alt.name) || String(i))}
						<div class="divided-item">
							<div class="row" style="justify-content: space-between;">
								<strong>{asText(alt.name) || `Option ${i + 1}`}</strong>
								{#if asText(alt.category)}
									<Badge>{asText(alt.category)}</Badge>
								{/if}
							</div>
							{#if asText(alt.summary)}
								<p class="prose-block" style="margin-top: 0.35rem;">{asText(alt.summary)}</p>
							{/if}
							{#if asStringList(alt.pros).length > 0 || asStringList(alt.cons).length > 0}
								<div class="grid-2" style="margin-top: 0.5rem;">
									{#if asStringList(alt.pros).length > 0}
										<div>
											<strong class="text-xs uppercase opacity-75">Pros</strong>
											<ul class="clean-list">
												{#each asStringList(alt.pros) as pro (pro)}
													<li>{pro}</li>
												{/each}
											</ul>
										</div>
									{/if}
									{#if asStringList(alt.cons).length > 0}
										<div>
											<strong class="text-xs uppercase opacity-75">Cons</strong>
											<ul class="clean-list">
												{#each asStringList(alt.cons) as con (con)}
													<li>{con}</li>
												{/each}
											</ul>
										</div>
									{/if}
								</div>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}

		{#if risks.length > 0}
			<div class="section-block">
				<h4 class="section-heading">Risks</h4>
				<div class="stack" style="gap: 0;">
					{#each risks as risk, i (asText(risk.description) || String(i))}
						<div class="divided-item">
							<div class="row" style="justify-content: space-between;">
								<span>{asText(risk.description)}</span>
								<div class="row" style="gap: 0.3rem;">
									{#if asText(risk.likelihood)}
										<Badge>Likelihood: {asText(risk.likelihood)}</Badge>
									{/if}
									{#if asText(risk.impact)}
										<Badge>Impact: {asText(risk.impact)}</Badge>
									{/if}
								</div>
							</div>
							{#if asText(risk.mitigation)}
								<p class="muted" style="margin: 0.35rem 0 0; font-size: 0.85rem;">
									Mitigation: {asText(risk.mitigation)}
								</p>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}
	{:else if artifactType === 'implementation_plan'}
		{#if planObjectives.length > 0 || prerequisites.length > 0}
			<div class="section-block grid-2">
				{#if planObjectives.length > 0}
					<div>
						<h4 class="section-heading">Objectives</h4>
						<ul class="clean-list">
							{#each planObjectives as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
				{#if prerequisites.length > 0}
					<div>
						<h4 class="section-heading">Prerequisites</h4>
						<ul class="clean-list">
							{#each prerequisites as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
			</div>
		{/if}

		{#if estimatesText}
			<div class="section-block">
				<h4 class="section-heading">Estimates & Confidence</h4>
				<p class="prose-block">{estimatesText}</p>
			</div>
		{/if}

		{#if phases.length > 0}
			<div class="section-block">
				<h4 class="section-heading">Phases</h4>
				<div class="stack" style="gap: 0;">
					{#each phases as phase, i (asText(phase.id) || String(i))}
						<div class="divided-item">
							<div class="row">
								{#if asText(phase.id)}
									<Badge>{asText(phase.id)}</Badge>
								{/if}
								<strong>{asText(phase.name)}</strong>
							</div>
							{#if asText(phase.objective)}
								<p class="prose-block" style="margin-top: 0.3rem;">{asText(phase.objective)}</p>
							{/if}
							{#if asStringList(phase.deliverables).length > 0}
								<ul class="clean-list" style="margin-top: 0.35rem;">
									{#each asStringList(phase.deliverables) as deliv (deliv)}
										<li>{deliv}</li>
									{/each}
								</ul>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}

		{#if tasks.length > 0}
			<div class="section-block">
				<h4 class="section-heading">Tasks</h4>
				<div class="stack" style="gap: 0;">
					{#each tasks as task, i (asText(task.id) || String(i))}
						<div class="divided-item">
							<div class="row" style="justify-content: space-between;">
								<div class="row">
									{#if asText(task.id)}
										<Badge>{asText(task.id)}</Badge>
									{/if}
									<strong>{asText(task.title)}</strong>
								</div>
								<div class="row" style="gap: 0.3rem;">
									{#if asText(task.phase_id)}
										<Badge>Phase: {asText(task.phase_id)}</Badge>
									{/if}
									{#if asText(task.estimate)}
										<Badge>{asText(task.estimate)}</Badge>
									{/if}
									{#if asText(task.estimate_confidence)}
										<Badge>{asText(task.estimate_confidence)}</Badge>
									{/if}
								</div>
							</div>
							{#if asText(task.description)}
								<p class="prose-block" style="margin-top: 0.35rem;">{asText(task.description)}</p>
							{/if}
							{#if asStringList(task.acceptance_criteria).length > 0}
								<ul class="clean-list" style="margin-top: 0.35rem;">
									{#each asStringList(task.acceptance_criteria) as ac (ac)}
										<li>{ac}</li>
									{/each}
								</ul>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}

		{#if deliverables.length > 0 || acceptanceCriteria.length > 0 || dependencies.length > 0}
			<div class="section-block stack" style="gap: 1.25rem;">
				{#if deliverables.length > 0 || acceptanceCriteria.length > 0}
					<div class="grid-2">
						{#if deliverables.length > 0}
							<div>
								<h4 class="section-heading">Deliverables</h4>
								<ul class="clean-list">
									{#each deliverables as item (item)}
										<li>{item}</li>
									{/each}
								</ul>
							</div>
						{/if}
						{#if acceptanceCriteria.length > 0}
							<div>
								<h4 class="section-heading">Acceptance Criteria</h4>
								<ul class="clean-list">
									{#each acceptanceCriteria as item (item)}
										<li>{item}</li>
									{/each}
								</ul>
							</div>
						{/if}
					</div>
				{/if}
				{#if dependencies.length > 0}
					<div>
						<h4 class="section-heading">Dependencies</h4>
						<ul class="clean-list">
							{#each dependencies as item (item)}
								<li>{item}</li>
							{/each}
						</ul>
					</div>
				{/if}
			</div>
		{/if}

		{#if risks.length > 0}
			<div class="section-block">
				<h4 class="section-heading">Risks</h4>
				<div class="stack" style="gap: 0;">
					{#each risks as risk, i (asText(risk.description) || String(i))}
						<div class="divided-item">
							<div class="row" style="justify-content: space-between;">
								<span>{asText(risk.description)}</span>
								<div class="row" style="gap: 0.3rem;">
									{#if asText(risk.likelihood)}
										<Badge>Likelihood: {asText(risk.likelihood)}</Badge>
									{/if}
									{#if asText(risk.impact)}
										<Badge>Impact: {asText(risk.impact)}</Badge>
									{/if}
								</div>
							</div>
							{#if asText(risk.mitigation)}
								<p class="muted" style="margin: 0.35rem 0 0; font-size: 0.85rem;">
									Mitigation: {asText(risk.mitigation)}
								</p>
							{/if}
						</div>
					{/each}
				</div>
			</div>
		{/if}
	{/if}
</div>

<style>
	.section-heading {
		margin: 0 0 0.5rem;
		font-size: 0.85rem;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--muted);
	}
	.prose-block {
		margin: 0;
		font-size: 0.92rem;
		line-height: 1.55;
		white-space: pre-wrap;
	}
	.clean-list {
		margin: 0;
		padding-left: 1.15rem;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		font-size: 0.9rem;
		line-height: 1.45;
	}
	.clean-list li + li {
		border-top: 1px solid var(--border);
		padding-top: 0.35rem;
	}
	.divided-item {
		padding: 0.55rem 0;
	}
	.divided-item + .divided-item {
		border-top: 1px solid var(--border);
	}
	.section-block {
		padding: 0;
	}
	.section-block + .section-block {
		margin-top: 1.25rem;
	}
	@media (min-width: 720px) {
		.grid-2 > div:nth-child(2) {
			border-left: 1px solid var(--border);
			padding-left: 1rem;
		}
	}
</style>

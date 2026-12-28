export type ProjectStatus = 'active' | 'archived' | 'completed';
export type SourceType = 'manual' | 'mom_json' | 'mom_markdown' | 'markdown' | 'pdf' | 'docx';
export type ProcessingStatus = 'pending' | 'processed' | 'failed';
export type ProviderType =
	| 'ollama'
	| 'llamacpp'
	| 'lmstudio'
	| 'vllm'
	| 'openai'
	| 'anthropic'
	| 'gemini'
	| 'openai_compatible';
export type AgentName = 'problem_analyst' | 'solution_architect' | 'implementation_planner';
export type RuntimeMode = 'external' | 'managed';
export type RunStatus =
	'queued' | 'running' | 'awaiting_approval' | 'completed' | 'failed' | 'cancelled';
export type AnalysisStage =
	'problem_analysis' | 'solution_design' | 'implementation_plan' | 'final_review';
export type ArtifactType = 'problem_brief' | 'solution_design' | 'implementation_plan';
export type ArtifactStatus = 'draft' | 'pending_approval' | 'approved' | 'rejected' | 'superseded';
export type ApprovalStatus =
	'pending' | 'approved' | 'rejected' | 'revision_requested' | 'superseded';

export interface Workspace {
	id: string;
	name: string;
	slug: string;
	is_personal: boolean;
	created_at: string;
	updated_at: string;
}

export interface Client {
	id: string;
	workspace_id: string | null;
	name: string;
	notes: string | null;
	created_at: string;
	updated_at: string;
}

export interface Project {
	id: string;
	workspace_id: string | null;
	client_id: string | null;
	name: string;
	description: string | null;
	status: ProjectStatus;
	created_at: string;
	updated_at: string;
}

export interface Source {
	id: string;
	project_id: string;
	name: string;
	source_type: SourceType;
	file_path: string | null;
	content_hash: string;
	processing_status: ProcessingStatus;
	metadata: Record<string, unknown>;
	imported_at: string;
}

export interface SourceChunk {
	id: number | null;
	source_id: string;
	chunk_index: number;
	content: string;
	location: Record<string, unknown>;
	token_estimate: number;
}

export interface SourceSearchHit {
	chunk: SourceChunk;
	source_name: string;
	source_type: SourceType;
	rank: number;
}

export interface ProviderCapabilities {
	text_generation: boolean;
	structured_json: boolean;
	tool_calling: boolean;
	streaming: boolean;
	embeddings: boolean;
	vision: boolean;
	model_discovery: boolean;
}

export interface ProviderDescriptor {
	provider_type: ProviderType;
	display_name: string;
	category: 'local' | 'cloud' | 'generic';
	default_endpoint: string;
	requires_api_key: boolean;
	supports_discovery: boolean;
	supports_pull: boolean;
	default_capabilities: ProviderCapabilities;
}

export interface ModelConfiguration {
	id: string;
	name: string;
	provider_type: ProviderType;
	runtime_mode: RuntimeMode;
	endpoint: string;
	model_identifier: string;
	context_window: number;
	generation_params: Record<string, unknown>;
	secret_ref: string | null;
	has_api_key: boolean;
	capabilities: ProviderCapabilities;
	provider_config: Record<string, unknown>;
	is_default: boolean;
	created_at: string;
	updated_at: string;
}

export interface AgentModelAssignment {
	agent_name: AgentName;
	model_config_id: string;
	updated_at: string;
}

export interface ModelHealth {
	healthy: boolean;
	provider_type: ProviderType;
	endpoint: string;
	model_identifier: string;
	model_available: boolean;
	runtime_mode: RuntimeMode;
	detail: string;
	error_kind: string | null;
	supports_discovery: boolean;
	capabilities: ProviderCapabilities;
	available_models: string[];
}

export interface AnalysisRun {
	id: string;
	project_id: string;
	status: RunStatus;
	current_stage: AnalysisStage;
	auto_advance: boolean;
	model_config_id: string | null;
	error_message: string | null;
	created_at: string;
	updated_at: string;
}

export interface AgentExecution {
	id: string;
	run_id: string;
	agent_name: string;
	stage: AnalysisStage;
	attempt: number;
	status: string;
	model_snapshot: Record<string, unknown>;
	prompt_tokens: number | null;
	completion_tokens: number | null;
	duration_ms: number | null;
	error_message: string | null;
	started_at: string;
	finished_at: string | null;
}

export interface SourceReference {
	source_id: string;
	chunk_id: number;
	source_name: string;
	location?: string | null;
	excerpt?: string | null;
}

export interface AgentArtifact {
	id: string;
	execution_id: string;
	artifact_type: ArtifactType;
	version: number;
	parent_artifact_id: string | null;
	created_by: 'agent' | 'user';
	schema_version: string;
	content: Record<string, unknown>;
	status: ArtifactStatus;
	created_at: string;
}

export interface Approval {
	id: string;
	artifact_id: string;
	status: ApprovalStatus;
	reviewer_notes: string | null;
	clarification_answers: Record<string, string>;
	decided_at: string | null;
	created_at: string;
}

export interface HealthStatus {
	status: string;
	database: string;
	foreign_keys: boolean;
}

export interface FileOutcome {
	filename: string;
	status: 'ingested' | 'duplicate' | 'error';
	source: Source | null;
	detail: string | null;
}

export interface ProblemCreateResponse {
	workspace: Workspace;
	project: Project;
	sources: Source[];
	file_outcomes: FileOutcome[];
	run: AnalysisRun | null;
}

import { logger } from './logger';
import type {
	AgentArtifact,
	AgentExecution,
	AgentModelAssignment,
	AgentName,
	AnalysisRun,
	AnalysisStage,
	Approval,
	ApprovalStatus,
	Client,
	HealthStatus,
	ModelConfiguration,
	ModelHealth,
	ProblemCreateResponse,
	Project,
	ProjectStatus,
	ProviderCapabilities,
	ProviderDescriptor,
	ProviderType,
	RuntimeMode,
	Source,
	SourceChunk,
	SourceSearchHit,
	SourceType,
	Workspace
} from './types';

export class ApiError extends Error {
	constructor(
		public readonly status: number,
		message: string
	) {
		super(message);
		this.name = 'ApiError';
	}
}

export interface ClientConfig {
	baseUrl: string;
	apiKey?: string;
}

export interface AnalysisStreamSnapshot {
	run: AnalysisRun;
	executions: AgentExecution[];
	artifacts: AgentArtifact[];
	approvals: Approval[];
}

export function createSageClient(config: ClientConfig) {
	const base = config.baseUrl.replace(/\/+$/, '');

	async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
		const headers = new Headers(init.headers);
		if (config.apiKey) {
			headers.set('Authorization', `Bearer ${config.apiKey}`);
		}
		if (!(init.body instanceof FormData) && !headers.has('Content-Type')) {
			headers.set('Content-Type', 'application/json');
		}

		const safePath = path.split('?')[0];
		let resp: Response;
		try {
			resp = await fetch(`${base}${path}`, { ...init, headers });
		} catch (err) {
			logger.error(
				{
					path: safePath,
					method: init.method ?? 'GET',
					errName: err instanceof Error ? err.name : 'UnknownError'
				},
				'API network request failed'
			);
			throw err;
		}
		if (!resp.ok) {
			let detail = `HTTP ${resp.status}`;
			try {
				const errJson = (await resp.json()) as { detail?: unknown };
				if (typeof errJson.detail === 'string') {
					detail = errJson.detail;
				}
			} catch {
				// fallback to status text
			}
			logger.error(
				{ path: safePath, method: init.method ?? 'GET', status: resp.status },
				'API request returned error status'
			);
			throw new ApiError(resp.status, detail);
		}
		if (resp.status === 204) {
			return undefined as T;
		}
		return (await resp.json()) as T;
	}

	return {
		health: () => request<HealthStatus>('/api/v1/health'),

		createProblem: (input: {
			title?: string;
			description?: string;
			files?: File[];
			workspace_id?: string;
			client_id?: string;
			model_config_id?: string;
			auto_advance?: boolean;
			start_analysis?: boolean;
		}) => {
			const form = new FormData();
			if (input.title?.trim()) form.append('title', input.title.trim());
			if (input.description?.trim()) form.append('description', input.description.trim());
			if (input.workspace_id) form.append('workspace_id', input.workspace_id);
			if (input.client_id) form.append('client_id', input.client_id);
			if (input.model_config_id) form.append('model_config_id', input.model_config_id);
			form.append('auto_advance', String(input.auto_advance ?? false));
			form.append('start_analysis', String(input.start_analysis ?? true));
			for (const file of input.files ?? []) {
				form.append('files', file);
			}
			return request<ProblemCreateResponse>('/api/v1/problems', {
				method: 'POST',
				body: form
			});
		},

		listWorkspaces: () => request<Workspace[]>('/api/v1/workspaces'),
		createWorkspace: (body: { name: string; slug?: string; is_personal?: boolean }) =>
			request<Workspace>('/api/v1/workspaces', {
				method: 'POST',
				body: JSON.stringify(body)
			}),
		updateWorkspace: (id: string, body: { name?: string; slug?: string }) =>
			request<Workspace>(`/api/v1/workspaces/${id}`, {
				method: 'PATCH',
				body: JSON.stringify(body)
			}),
		deleteWorkspace: (id: string) =>
			request<void>(`/api/v1/workspaces/${id}`, { method: 'DELETE' }),

		listClients: (workspaceId: string) =>
			request<Client[]>(`/api/v1/workspaces/${workspaceId}/clients`),
		listAllClients: (workspaceId?: string) => {
			const qs = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : '';
			return request<Client[]>(`/api/v1/clients${qs}`);
		},
		createClient: (workspaceId: string, body: { name: string; notes?: string }) =>
			request<Client>(`/api/v1/workspaces/${workspaceId}/clients`, {
				method: 'POST',
				body: JSON.stringify(body)
			}),
		createStandaloneClient: (body: {
			name: string;
			notes?: string;
			workspace_id?: string | null;
		}) =>
			request<Client>('/api/v1/clients', {
				method: 'POST',
				body: JSON.stringify(body)
			}),
		updateClient: (
			id: string,
			body: { name?: string; notes?: string; workspace_id?: string | null }
		) =>
			request<Client>(`/api/v1/clients/${id}`, {
				method: 'PATCH',
				body: JSON.stringify(body)
			}),
		deleteClient: (id: string) => request<void>(`/api/v1/clients/${id}`, { method: 'DELETE' }),

		listProjects: (workspaceId: string, clientId?: string) => {
			const qs = clientId ? `?client_id=${encodeURIComponent(clientId)}` : '';
			return request<Project[]>(`/api/v1/workspaces/${workspaceId}/projects${qs}`);
		},
		listAllProjects: (filters?: { workspace_id?: string; client_id?: string }) => {
			const params = new URLSearchParams();
			if (filters?.workspace_id) params.set('workspace_id', filters.workspace_id);
			if (filters?.client_id) params.set('client_id', filters.client_id);
			const qs = params.toString();
			return request<Project[]>(`/api/v1/projects${qs ? `?${qs}` : ''}`);
		},
		createProject: (
			workspaceId: string,
			body: { name: string; client_id?: string | null; description?: string }
		) =>
			request<Project>(`/api/v1/workspaces/${workspaceId}/projects`, {
				method: 'POST',
				body: JSON.stringify(body)
			}),
		createStandaloneProject: (body: {
			name: string;
			workspace_id?: string | null;
			client_id?: string | null;
			description?: string;
		}) =>
			request<Project>('/api/v1/projects', {
				method: 'POST',
				body: JSON.stringify(body)
			}),
		updateProject: (
			id: string,
			body: {
				name?: string;
				description?: string;
				status?: ProjectStatus;
				workspace_id?: string | null;
				client_id?: string | null;
			}
		) =>
			request<Project>(`/api/v1/projects/${id}`, {
				method: 'PATCH',
				body: JSON.stringify(body)
			}),
		deleteProject: (id: string) => request<void>(`/api/v1/projects/${id}`, { method: 'DELETE' }),

		listSources: (projectId: string) => request<Source[]>(`/api/v1/projects/${projectId}/sources`),
		ingestManualSource: (projectId: string, body: { name: string; content: string }) =>
			request<{ source: Source; chunk_count: number }>(
				`/api/v1/projects/${projectId}/sources/manual`,
				{ method: 'POST', body: JSON.stringify(body) }
			),
		uploadSourceFile: (projectId: string, file: File, sourceType?: SourceType, name?: string) => {
			const form = new FormData();
			form.append('file', file);
			if (sourceType) form.append('source_type', sourceType);
			if (name) form.append('name', name);
			return request<{ source: Source; chunk_count: number }>(
				`/api/v1/projects/${projectId}/sources/upload`,
				{ method: 'POST', body: form }
			);
		},
		searchSources: (projectId: string, query: string, limit = 20) =>
			request<SourceSearchHit[]>(
				`/api/v1/projects/${projectId}/sources/search?q=${encodeURIComponent(query)}&limit=${limit}`
			),
		listSourceChunks: (sourceId: string) =>
			request<SourceChunk[]>(`/api/v1/sources/${sourceId}/chunks`),
		deleteSource: (sourceId: string) =>
			request<void>(`/api/v1/sources/${sourceId}`, { method: 'DELETE' }),

		listProviders: () => request<ProviderDescriptor[]>('/api/v1/models/providers'),
		listModels: () => request<ModelConfiguration[]>('/api/v1/models'),
		createModel: (body: {
			name: string;
			provider_type?: ProviderType;
			runtime_mode: RuntimeMode;
			endpoint?: string;
			model_identifier: string;
			context_window: number;
			is_default: boolean;
			api_key?: string;
			secret_ref?: string;
			capabilities?: Partial<ProviderCapabilities>;
			provider_config?: Record<string, unknown>;
		}) =>
			request<ModelConfiguration>('/api/v1/models', {
				method: 'POST',
				body: JSON.stringify({ provider_type: 'ollama', ...body })
			}),
		updateModel: (
			id: string,
			body: Partial<ModelConfiguration> & { api_key?: string; clear_api_key?: boolean }
		) =>
			request<ModelConfiguration>(`/api/v1/models/${id}`, {
				method: 'PATCH',
				body: JSON.stringify(body)
			}),
		deleteModel: (id: string) => request<void>(`/api/v1/models/${id}`, { method: 'DELETE' }),
		checkModelHealth: (id: string) =>
			request<ModelHealth>(`/api/v1/models/${id}/health`, { method: 'POST' }),
		discoverModels: (id: string) => request<string[]>(`/api/v1/models/${id}/discover`),
		pullModel: (id: string) =>
			request<ModelHealth>(`/api/v1/models/${id}/pull`, { method: 'POST' }),
		listAgentAssignments: () => request<AgentModelAssignment[]>('/api/v1/models/assignments'),
		setAgentAssignment: (agentName: AgentName, modelConfigId: string) =>
			request<AgentModelAssignment>(`/api/v1/models/assignments/${agentName}`, {
				method: 'PUT',
				body: JSON.stringify({ model_config_id: modelConfigId })
			}),
		clearAgentAssignment: (agentName: AgentName) =>
			request<void>(`/api/v1/models/assignments/${agentName}`, { method: 'DELETE' }),

		listAnalyses: (projectId: string) =>
			request<AnalysisRun[]>(`/api/v1/projects/${projectId}/analyses`),
		startAnalysis: (
			projectId: string,
			body: { model_config_id?: string | null; auto_advance?: boolean }
		) =>
			request<AnalysisRun>(`/api/v1/projects/${projectId}/analyses`, {
				method: 'POST',
				body: JSON.stringify(body)
			}),
		getAnalysis: (runId: string) => request<AnalysisRun>(`/api/v1/analyses/${runId}`),
		listExecutions: (runId: string) =>
			request<AgentExecution[]>(`/api/v1/analyses/${runId}/executions`),
		listRunArtifacts: (runId: string) =>
			request<AgentArtifact[]>(`/api/v1/analyses/${runId}/artifacts`),
		listRunApprovals: (runId: string) => request<Approval[]>(`/api/v1/analyses/${runId}/approvals`),
		streamAnalysis: async (
			runId: string,
			handlers: {
				onSnapshot: (snapshot: AnalysisStreamSnapshot) => void;
				onError?: (err: Error) => void;
				signal?: AbortSignal;
			}
		): Promise<void> => {
			const headers = new Headers({ Accept: 'text/event-stream' });
			if (config.apiKey) {
				headers.set('Authorization', `Bearer ${config.apiKey}`);
			}
			try {
				const resp = await fetch(`${base}/api/v1/analyses/${runId}/stream`, {
					headers,
					signal: handlers.signal
				});
				if (!resp.ok) {
					throw new ApiError(resp.status, `Stream failed with HTTP ${resp.status}`);
				}
				if (!resp.body) {
					return;
				}
				const reader = resp.body.getReader();
				const decoder = new TextDecoder();
				let buffer = '';
				while (true) {
					const { done, value } = await reader.read();
					if (done) break;
					buffer += decoder.decode(value, { stream: true });
					const frames = buffer.split(/\r?\n\r?\n/);
					buffer = frames.pop() ?? '';
					for (const frame of frames) {
						let eventName = 'message';
						const dataLines: string[] = [];
						for (const line of frame.split(/\r?\n/)) {
							if (!line || line.startsWith(':')) continue;
							if (line.startsWith('event:')) {
								eventName = line.slice(6).trim();
							} else if (line.startsWith('data:')) {
								dataLines.push(line.slice(5).trimStart());
							}
						}
						if (eventName === 'snapshot' && dataLines.length > 0) {
							handlers.onSnapshot(JSON.parse(dataLines.join('\n')) as AnalysisStreamSnapshot);
						}
					}
				}
			} catch (err) {
				if (err instanceof DOMException && err.name === 'AbortError') {
					return;
				}
				if (handlers.onError) {
					handlers.onError(err instanceof Error ? err : new Error(String(err)));
				}
			}
		},
		cancelAnalysis: (runId: string) =>
			request<AnalysisRun>(`/api/v1/analyses/${runId}/cancel`, { method: 'POST' }),
		retryAnalysis: (runId: string) =>
			request<AnalysisRun>(`/api/v1/analyses/${runId}/retry`, { method: 'POST' }),
		rollbackAnalysis: (runId: string, target_stage: AnalysisStage) =>
			request<AnalysisRun>(`/api/v1/analyses/${runId}/rollback`, {
				method: 'POST',
				body: JSON.stringify({ target_stage })
			}),

		reviseArtifact: (artifactId: string, content: Record<string, unknown>) =>
			request<AgentArtifact>(`/api/v1/artifacts/${artifactId}/revise`, {
				method: 'POST',
				body: JSON.stringify({ content })
			}),
		exportArtifactMarkdown: async (artifactId: string): Promise<string> => {
			const headers = new Headers();
			if (config.apiKey) {
				headers.set('Authorization', `Bearer ${config.apiKey}`);
			}
			const resp = await fetch(`${base}/api/v1/artifacts/${artifactId}/export?format=markdown`, {
				headers
			});
			if (!resp.ok) {
				throw new ApiError(resp.status, `HTTP ${resp.status}`);
			}
			return resp.text();
		},
		decideApproval: (
			approvalId: string,
			body: {
				decision: ApprovalStatus;
				reviewer_notes?: string;
				clarification_answers?: Record<string, string>;
			}
		) =>
			request<Approval>(`/api/v1/approvals/${approvalId}/decide`, {
				method: 'POST',
				body: JSON.stringify(body)
			})
	};
}

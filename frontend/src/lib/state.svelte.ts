import { createSageClient } from './api';
import type { Project, Workspace } from './types';

const LS_API_URL = 'sage.apiUrl';
const LS_API_KEY = 'sage.apiKey';
const LS_WORKSPACE_ID = 'sage.workspaceId';
const LS_PROJECT_ID = 'sage.projectId';

function readStorage(key: string, fallback = ''): string {
	if (typeof window === 'undefined') return fallback;
	return window.localStorage.getItem(key) ?? fallback;
}

function writeStorage(key: string, value: string): void {
	if (typeof window === 'undefined') return;
	if (value) {
		window.localStorage.setItem(key, value);
	} else {
		window.localStorage.removeItem(key);
	}
}

class SageAppStore {
	apiUrl = $state(readStorage(LS_API_URL, ''));
	apiKey = $state(readStorage(LS_API_KEY, ''));
	selectedWorkspaceId = $state(readStorage(LS_WORKSPACE_ID, ''));
	selectedProjectId = $state(readStorage(LS_PROJECT_ID, ''));
	workspaces = $state<Workspace[]>([]);
	projects = $state<Project[]>([]);
	loading = $state(false);
	error = $state<string | null>(null);
	newProblemOpen = $state(false);
	newProjectOpen = $state(false);

	get client() {
		return createSageClient({
			baseUrl: this.apiUrl,
			apiKey: this.apiKey || undefined
		});
	}

	get activeWorkspace(): Workspace | undefined {
		return this.workspaces.find((w) => w.id === this.selectedWorkspaceId) ?? this.workspaces[0];
	}

	get activeProject(): Project | undefined {
		return this.projects.find((p) => p.id === this.selectedProjectId) ?? this.projects[0];
	}

	setApiSettings(url: string, key: string): void {
		this.apiUrl = url.trim();
		this.apiKey = key.trim();
		writeStorage(LS_API_URL, this.apiUrl);
		writeStorage(LS_API_KEY, this.apiKey);
	}

	selectWorkspace(id: string): void {
		this.selectedWorkspaceId = id;
		writeStorage(LS_WORKSPACE_ID, id);
	}

	selectProject(id: string): void {
		this.selectedProjectId = id;
		writeStorage(LS_PROJECT_ID, id);
	}

	async refreshContext(): Promise<void> {
		this.loading = true;
		this.error = null;
		try {
			this.workspaces = await this.client.listWorkspaces();
			if (!this.activeWorkspace && this.workspaces.length > 0) {
				this.selectWorkspace(this.workspaces[0].id);
			} else if (this.activeWorkspace) {
				this.selectWorkspace(this.activeWorkspace.id);
			}
			if (this.activeWorkspace) {
				this.projects = await this.client.listProjects(this.activeWorkspace.id);
				if (
					this.projects.length > 0 &&
					!this.projects.some((p) => p.id === this.selectedProjectId)
				) {
					this.selectProject(this.projects[0].id);
				}
			} else {
				this.projects = [];
			}
		} catch (err) {
			this.error = err instanceof Error ? err.message : 'Failed to load SAGE context';
		} finally {
			this.loading = false;
		}
	}
}

export const appStore = new SageAppStore();

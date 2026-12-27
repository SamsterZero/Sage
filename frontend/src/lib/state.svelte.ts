import { createSageClient } from './api';
import { toUserErrorMessage } from './errors';
import { logger } from './logger';
import type { Client, Project, Workspace } from './types';

const LS_API_URL = 'sage.apiUrl';
const LS_API_KEY = 'sage.apiKey';
const LS_WORKSPACE_ID = 'sage.workspaceId';
const LS_CLIENT_ID = 'sage.clientId';
const LS_PROJECT_ID = 'sage.projectId';
const LS_THEME = 'sage.theme';
const LS_SIDEBAR = 'sage.sidebarCollapsed';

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
	selectedClientId = $state(readStorage(LS_CLIENT_ID, ''));
	selectedProjectId = $state(readStorage(LS_PROJECT_ID, ''));
	workspaces = $state<Workspace[]>([]);
	clients = $state<Client[]>([]);
	projects = $state<Project[]>([]);
	loading = $state(false);
	error = $state<string | null>(null);
	newProblemOpen = $state(false);
	newProjectOpen = $state(false);
	theme = $state<'dark' | 'light'>(readStorage(LS_THEME, 'dark') === 'light' ? 'light' : 'dark');
	sidebarCollapsed = $state(readStorage(LS_SIDEBAR, '') === 'true');

	get client() {
		return createSageClient({
			baseUrl: this.apiUrl,
			apiKey: this.apiKey || undefined
		});
	}

	get activeWorkspace(): Workspace | undefined {
		return this.workspaces.find((w) => w.id === this.selectedWorkspaceId) ?? this.workspaces[0];
	}

	get activeClient(): Client | undefined {
		return this.clients.find((c) => c.id === this.selectedClientId);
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

	selectClient(id: string): void {
		this.selectedClientId = id;
		writeStorage(LS_CLIENT_ID, id);
	}

	selectProject(id: string): void {
		this.selectedProjectId = id;
		writeStorage(LS_PROJECT_ID, id);
	}

	applyTheme(): void {
		if (typeof document !== 'undefined') {
			document.documentElement.dataset.theme = this.theme;
			document.documentElement.style.colorScheme = this.theme;
		}
	}

	toggleTheme(): void {
		this.theme = this.theme === 'dark' ? 'light' : 'dark';
		writeStorage(LS_THEME, this.theme);
		this.applyTheme();
	}

	toggleSidebar(): void {
		this.sidebarCollapsed = !this.sidebarCollapsed;
		writeStorage(LS_SIDEBAR, String(this.sidebarCollapsed));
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
				this.clients = await this.client.listClients(this.activeWorkspace.id);
				if (this.selectedClientId && !this.clients.some((c) => c.id === this.selectedClientId)) {
					this.selectClient('');
				}
				this.projects = await this.client.listProjects(
					this.activeWorkspace.id,
					this.selectedClientId || undefined
				);
				if (
					this.projects.length > 0 &&
					!this.projects.some((p) => p.id === this.selectedProjectId)
				) {
					this.selectProject(this.projects[0].id);
				}
			} else {
				this.clients = [];
				this.projects = [];
			}
		} catch (err) {
			logger.error(
				{ err: err instanceof Error ? err.message : String(err) },
				'Failed to load SAGE context'
			);
			this.error = toUserErrorMessage(err, 'Failed to load SAGE context. Please try again.');
		} finally {
			this.loading = false;
		}
	}
}

export const appStore = new SageAppStore();

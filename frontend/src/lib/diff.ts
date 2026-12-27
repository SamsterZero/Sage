export interface DiffEntry {
	key: string;
	kind: 'added' | 'removed' | 'changed';
	before: string;
	after: string;
}

export function computeJsonDiff(
	prev: Record<string, unknown>,
	next: Record<string, unknown>
): DiffEntry[] {
	const keys = new Set([...Object.keys(prev), ...Object.keys(next)]);
	const diffs: DiffEntry[] = [];

	for (const key of [...keys].sort()) {
		const hasPrev = key in prev;
		const hasNext = key in next;
		const before = hasPrev ? JSON.stringify(prev[key], null, 2) : '';
		const after = hasNext ? JSON.stringify(next[key], null, 2) : '';

		if (!hasPrev && hasNext) {
			diffs.push({ key, kind: 'added', before: '', after });
		} else if (hasPrev && !hasNext) {
			diffs.push({ key, kind: 'removed', before, after: '' });
		} else if (before !== after) {
			diffs.push({ key, kind: 'changed', before, after });
		}
	}

	return diffs;
}

export function statusBadgeClass(status: string): string {
	if (status === 'approved' || status === 'completed' || status === 'processed') return 'ok';
	if (status === 'awaiting_approval' || status === 'pending_approval' || status === 'pending')
		return 'warn';
	if (status === 'failed' || status === 'rejected' || status === 'cancelled') return 'danger';
	return '';
}

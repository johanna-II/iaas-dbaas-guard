export function normalizeStatus(status: string | undefined): 'pass' | 'fail' | 'skip' | 'idle' {
  if (!status) return 'idle'
  if (status === 'pass' || status === 'ok') return 'pass'
  if (status === 'fail' || status === 'error') return 'fail'
  if (status === 'skip' || status === 'skipped') return 'skip'
  return 'idle'
}

export function statusLabel(status: string | undefined): string {
  const normalized = normalizeStatus(status)
  if (normalized === 'idle') return status || 'idle'
  return normalized
}

export function statusClass(status: string | undefined): string {
  const normalized = normalizeStatus(status)
  if (normalized === 'pass') return 'badge-success'
  if (normalized === 'fail') return 'badge-danger'
  if (normalized === 'skip') return 'badge-warning'
  return 'badge-neutral'
}

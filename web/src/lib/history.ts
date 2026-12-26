import type { RunPayload } from './api'

export const HISTORY_KEY = 'guard-run-history'
const LIMIT = 12
const EMPTY: HistoryEntry[] = []
const listeners = new Set<() => void>()
let cachedRaw: string | null = null
let cachedHistory: HistoryEntry[] = EMPTY

export type HistoryEntry = {
  runId: string
  savedAt: string
  scenario: string
  engine: string
  ok: boolean
  tempestStatus: string
  gossStatus: string
  payload: RunPayload
}

function laneStatus(payload: RunPayload, key: 'tempest' | 'goss'): string {
  const fromLanes = payload.lanes?.[key]?.status
  if (fromLanes) return fromLanes
  if (key === 'tempest') {
    if (payload.tempest_failed) return 'fail'
    if (payload.tempest_checks?.length) return 'pass'
    return 'skip'
  }
  if (payload.goss_failed) return 'fail'
  if (payload.goss_checks?.length) return 'pass'
  return 'skip'
}

function canUseStorage(): boolean {
  return typeof window !== 'undefined' && typeof window.localStorage !== 'undefined'
}

function emit(): void {
  listeners.forEach((listener) => listener())
}

export function subscribeHistory(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function getServerHistory(): HistoryEntry[] {
  return EMPTY
}

export function readHistory(): HistoryEntry[] {
  if (!canUseStorage()) return EMPTY
  try {
    const raw = window.localStorage.getItem(HISTORY_KEY)
    if (raw === cachedRaw) return cachedHistory
    cachedRaw = raw
    if (!raw) {
      cachedHistory = EMPTY
      return cachedHistory
    }
    const parsed = JSON.parse(raw) as HistoryEntry[]
    cachedHistory = Array.isArray(parsed)
      ? parsed.map((entry) => ({
          ...entry,
          tempestStatus: entry.tempestStatus || laneStatus(entry.payload || { ok: false }, 'tempest'),
          gossStatus: entry.gossStatus || laneStatus(entry.payload || { ok: false }, 'goss'),
        }))
      : EMPTY
    return cachedHistory
  } catch {
    return EMPTY
  }
}

export function writeHistory(entries: HistoryEntry[]): void {
  if (!canUseStorage()) return
  const raw = JSON.stringify(entries.slice(0, LIMIT))
  window.localStorage.setItem(HISTORY_KEY, raw)
  cachedRaw = raw
  cachedHistory = entries.slice(0, LIMIT)
  emit()
}

export function rememberRun(payload: RunPayload): HistoryEntry[] {
  const runId = payload.runId || `local-${Date.now()}`
  const entry: HistoryEntry = {
    runId,
    savedAt: new Date().toISOString(),
    scenario: payload.scenario || 'ok',
    engine: payload.engine || 'postgres-public',
    ok: Boolean(payload.ok),
    tempestStatus: laneStatus(payload, 'tempest'),
    gossStatus: laneStatus(payload, 'goss'),
    payload: { ...payload, runId },
  }
  const next = [entry, ...readHistory().filter((item) => item.runId !== runId)].slice(0, LIMIT)
  writeHistory(next)
  return next
}
